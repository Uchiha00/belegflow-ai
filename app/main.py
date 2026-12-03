from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.database import (
    VALID_STATUSES,
    create_invoice,
    delete_invoice,
    get_invoice,
    get_kpis,
    init_db,
    list_invoices,
    update_invoice_status,
)
from app.exporter import build_datev_csv
from app.extractor import extract_invoice_fields, extract_text_from_upload
from app.samples import get_samples
from app.validator import format_iban_grouped, validate_invoice

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="BelegFlow AI",
    description="KI-gestützte Extraktion, Validierung und DATEV-Export für deutsche Eingangsrechnungen",
    version="1.0.0",
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


class ExtractTextRequest(BaseModel):
    text: str = Field(..., min_length=5)
    openai_api_key: str | None = None
    gemini_api_key: str | None = None
    provider: str | None = "auto"


class InvoiceCreateRequest(BaseModel):
    Rechnungsnummer: str = ""
    Datum: str = ""
    Lieferant: str = ""
    IBAN: str = ""
    Nettobetrag: float = 0.0
    MwSt_Satz: float = 19.0
    MwSt_Betrag: float = 0.0
    Bruttobetrag: float = 0.0
    Zahlungsziel: str = ""
    Kategorie: str = "Sonstiges"
    status: str | None = None
    extraction_mode: str = "Smart Demo Mode"
    raw_text: str = ""


class ValidatePreviewRequest(BaseModel):
    Rechnungsnummer: str = ""
    Datum: str = ""
    Lieferant: str = ""
    IBAN: str = ""
    Nettobetrag: float = 0.0
    MwSt_Satz: float = 19.0
    MwSt_Betrag: float = 0.0
    Bruttobetrag: float = 0.0
    Zahlungsziel: str = ""
    Kategorie: str = "Sonstiges"


class StatusUpdateRequest(BaseModel):
    status: str


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
async def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "app": "BelegFlow AI",
        "env_keys": {
            "openai": bool(os.getenv("OPENAI_API_KEY")),
            "gemini": bool(os.getenv("GEMINI_API_KEY")),
        },
    }


@app.get("/api/samples")
async def api_samples() -> dict[str, Any]:
    return {"samples": get_samples()}


@app.post("/api/extract")
async def api_extract_text(payload: ExtractTextRequest) -> dict[str, Any]:
    try:
        fields, mode = await extract_invoice_fields(
            text=payload.text,
            openai_api_key=payload.openai_api_key,
            gemini_api_key=payload.gemini_api_key,
            preferred_provider=payload.provider,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    warnings = validate_invoice(fields)
    recommended_status = "Klärungsbedarf" if warnings else "Geprüft"
    return {
        "fields": fields,
        "warnings": warnings,
        "recommended_status": recommended_status,
        "extraction_mode": mode,
        "source_type": "Rohtext",
        "raw_text": payload.text,
    }


@app.post("/api/extract-file")
async def api_extract_file(
    file: UploadFile = File(...),
    openai_api_key: str | None = Form(default=None),
    gemini_api_key: str | None = Form(default=None),
    provider: str | None = Form(default="auto"),
) -> dict[str, Any]:
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Die hochgeladene Datei ist leer.")

    try:
        raw_text, source_type = extract_text_from_upload(file.filename or "beleg.txt", content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    try:
        fields, mode = await extract_invoice_fields(
            text=raw_text,
            openai_api_key=openai_api_key,
            gemini_api_key=gemini_api_key,
            preferred_provider=provider,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    warnings = validate_invoice(fields)
    recommended_status = "Klärungsbedarf" if warnings else "Geprüft"
    return {
        "fields": fields,
        "warnings": warnings,
        "recommended_status": recommended_status,
        "extraction_mode": mode,
        "source_type": source_type,
        "filename": file.filename,
        "raw_text": raw_text,
    }


@app.post("/api/validate")
async def api_validate_preview(payload: ValidatePreviewRequest) -> dict[str, Any]:
    data = payload.model_dump()
    warnings = validate_invoice(data)
    return {
        "warnings": warnings,
        "recommended_status": "Klärungsbedarf" if warnings else "Geprüft",
    }


@app.get("/api/invoices")
async def api_list_invoices(
    status: str | None = Query(default=None),
    search: str | None = Query(default=None),
) -> dict[str, Any]:
    invoices = list_invoices(status=status, search=search)
    kpis = get_kpis()
    return {"invoices": invoices, "kpis": kpis}


@app.post("/api/invoices")
async def api_create_invoice(payload: InvoiceCreateRequest) -> dict[str, Any]:
    data = payload.model_dump()
    if data.get("IBAN"):
        data["IBAN"] = format_iban_grouped(data["IBAN"])
    warnings = validate_invoice(data)

    chosen_status = data.get("status")
    if chosen_status not in VALID_STATUSES:
        chosen_status = "Klärungsbedarf" if warnings else "Geprüft"

    saved = create_invoice(
        {
            "rechnungsnummer": data["Rechnungsnummer"],
            "datum": data["Datum"],
            "lieferant": data["Lieferant"],
            "iban": data["IBAN"],
            "nettobetrag": data["Nettobetrag"],
            "mwst_satz": data["MwSt_Satz"],
            "mwst_betrag": data["MwSt_Betrag"],
            "bruttobetrag": data["Bruttobetrag"],
            "zahlungsziel": data["Zahlungsziel"],
            "kategorie": data["Kategorie"],
            "status": chosen_status,
            "warnings": warnings,
            "extraction_mode": data["extraction_mode"],
            "raw_text": data["raw_text"],
        }
    )
    return {"invoice": saved, "kpis": get_kpis()}


@app.patch("/api/invoices/{invoice_id}/status")
async def api_update_status(
    invoice_id: int, payload: StatusUpdateRequest
) -> dict[str, Any]:
    if payload.status not in VALID_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"Ungültiger Status. Erlaubt: {', '.join(VALID_STATUSES)}",
        )
    updated = update_invoice_status(invoice_id, payload.status)
    if not updated:
        raise HTTPException(status_code=404, detail="Beleg nicht gefunden.")
    return {"invoice": updated, "kpis": get_kpis()}


@app.delete("/api/invoices/{invoice_id}")
async def api_delete_invoice(invoice_id: int) -> dict[str, Any]:
    existing = get_invoice(invoice_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Beleg nicht gefunden.")
    delete_invoice(invoice_id)
    return {"deleted": True, "kpis": get_kpis()}


@app.get("/api/export/csv")
async def api_export_csv(status: str | None = Query(default=None)) -> Response:
    invoices = list_invoices(status=status)
    csv_bytes = build_datev_csv(invoices)
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="BelegFlow_DATEV_Export.csv"'
        },
    )
