from __future__ import annotations

import io
import json
import os
import re
from typing import Any

import httpx

from app.validator import format_iban_grouped

EXPECTED_FIELDS = (
    "Rechnungsnummer",
    "Datum",
    "Lieferant",
    "IBAN",
    "Nettobetrag",
    "MwSt_Satz",
    "MwSt_Betrag",
    "Bruttobetrag",
    "Zahlungsziel",
    "Kategorie",
)

SYSTEM_PROMPT = """Du bist ein präziser KI-Extraktor für deutsche Geschäftsrechnungen und Lieferscheine.
Extrahiere exakt folgende Felder als valides JSON-Objekt:
- Rechnungsnummer (string)
- Datum (string im Format DD.MM.YYYY)
- Lieferant (string, Firmenname des Rechnungsstellers)
- IBAN (string, genau wie im Dokument inkl. evtl. Fehler, nicht korrigieren)
- Nettobetrag (number, Dezimalzahl mit Punkt)
- MwSt_Satz (number, z.B. 19 oder 7)
- MwSt_Betrag (number, Dezimalzahl mit Punkt)
- Bruttobetrag (number, Dezimalzahl mit Punkt, exakt wie im Dokument ausgewiesen - NICHT neu berechnen!)
- Zahlungsziel (string)
- Kategorie (string, z.B. "IT & Software", "Logistik & Versand", "Büroausstattung", "Beratung & Dienstleistung", "Sonstiges")

Wichtig: Übernimm Zahlenwerte (insbesondere Bruttobetrag und IBAN) exakt so, wie sie im Text stehen, damit nachgelagerte Prüfregeln Rechenfehler oder IBAN-Fehler erkennen können. Antworte ausschließlich mit dem JSON-Objekt."""


def extract_text_from_upload(filename: str, content: bytes) -> tuple[str, str]:
    """Extract plain text from .txt or .pdf bytes with graceful fallback."""
    lower_name = (filename or "").lower()
    if lower_name.endswith(".pdf"):
        try:
            from pypdf import PdfReader  # type: ignore

            reader = PdfReader(io.BytesIO(content))
            pages = [(page.extract_text() or "").strip() for page in reader.pages]
            extracted = "\n\n".join(p for p in pages if p)
            if extracted.strip():
                return extracted, "PDF (pypdf)"
        except ImportError:
            pass
        except Exception:
            pass

        # Graceful fallback: extract readable text strings from uncompressed PDF streams
        decoded = content.decode("latin-1", errors="ignore")
        text_chunks = re.findall(r"\(([^()]{3,200})\)", decoded)
        cleaned = "\n".join(
            chunk.replace("\\(", "(").replace("\\)", ")")
            for chunk in text_chunks
            if any(c.isalpha() for c in chunk)
        ).strip()
        if len(cleaned) >= 20:
            return cleaned, "PDF (Fallback-Parser)"
        raise ValueError(
            "Aus der PDF-Datei konnte kein Text extrahiert werden (möglicherweise ein reiner Bild-Scan)."
        )

    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            text = content.decode(encoding)
            if text.strip():
                return text.strip(), "Textdatei"
        except UnicodeDecodeError:
            continue
    raise ValueError("Die hochgeladene Datei konnte nicht als Text gelesen werden.")


def parse_german_number(raw: Any, default: float = 0.0) -> float:
    if raw is None:
        return default
    if isinstance(raw, (int, float)):
        return round(float(raw), 2)
    text = str(raw).strip()
    if not text:
        return default
    # Strip currency symbols, spaces, percent signs
    text = re.sub(r"[€EUR\s%]", "", text, flags=re.IGNORECASE)
    # Keep digits, comma, dot, minus
    text = re.sub(r"[^0-9,.\-]", "", text)
    if not text or text in {"-", ".", ","}:
        return default
    # German format: 1.234,56 -> 1234.56
    if "," in text and "." in text:
        if text.rfind(",") > text.rfind("."):
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", "")
    elif "," in text:
        text = text.replace(",", ".")
    try:
        return round(float(text), 2)
    except ValueError:
        return default


def _infer_category(text: str) -> str:
    lower = text.lower()
    explicit = re.search(r"(?im)^kategorie\s*[:\-]\s*(.+)$", text)
    if explicit:
        return explicit.group(1).strip()

    rules = [
        ("IT & Software", ("cloud", "software", "server", "hosting", "lizenz", "it-", "security", "firewall", "saas")),
        ("Logistik & Versand", ("spedition", "logistik", "fracht", "palette", "kurier", "lieferung", "versand", "maut")),
        ("Büroausstattung", ("bürostuhl", "büromöbel", "schreibtisch", "docking", "monitor", "papier", "toner", "büro")),
        ("Beratung & Dienstleistung", ("beratung", "consulting", "workshop", "honorar", "audit", "rechtsanwalt", "steuerberater")),
        ("Telekommunikation", ("mobilfunk", "internet", "glasfaser", "telefon", "telekom")),
        ("Energie & Betrieb", ("strom", "gas", "energie", "heizung", "miete", "nebenkosten")),
    ]
    for category, keywords in rules:
        if any(kw in lower for kw in keywords):
            return category
    return "Sonstiges"


def _extract_supplier(text: str) -> str:
    explicit = re.search(
        r"(?im)^(?:lieferant|rechnungssteller|absender|firma)\s*[:\-]\s*(.+)$", text
    )
    if explicit:
        return explicit.group(1).strip()

    lines = [line.strip() for line in text.splitlines() if line.strip()]
    legal_pattern = re.compile(
        r"\b(GmbH|mbH|AG|KG|OHG|UG|GbR|e\.K\.|SE|GmbH\s*&\s*Co\.\s*KG)\b",
        re.IGNORECASE,
    )
    for line in lines[:8]:
        if legal_pattern.search(line) and not line.lower().startswith(("handelsregister", "amtsgericht")):
            return line

    for line in lines[:5]:
        if not re.match(r"^(rechnung|lieferschein|datum|beleg)", line, re.IGNORECASE):
            return line
    return ""


def _extract_amount(text: str, patterns: list[str]) -> float:
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
        if match:
            val = parse_german_number(match.group(1))
            if val != 0.0:
                return val
    return 0.0


def extract_smart_demo(text: str) -> dict[str, Any]:
    """Deterministic regex + heuristic parser for German invoices and delivery notes."""
    inv_match = re.search(
        r"(?im)(?:rechnungsnummer|rechnungs-?nr\.?|belegnummer|beleg-?nr\.?|lieferschein-?nr\.?)\s*[:#\-]?\s*([A-Z0-9][A-Z0-9\-/]{2,30})",
        text,
    )
    rechnungsnummer = inv_match.group(1).strip() if inv_match else ""

    date_match = re.search(
        r"(?im)(?:rechnungsdatum|belegdatum|datum)\s*[:\-]?\s*(\d{2}\.\d{2}\.\d{4}|\d{4}-\d{2}-\d{2})",
        text,
    )
    if not date_match:
        date_match = re.search(r"\b(\d{2}\.\d{2}\.\d{4})\b", text)
    datum = date_match.group(1).strip() if date_match else ""
    if re.match(r"^\d{4}-\d{2}-\d{2}$", datum):
        yyyy, mm, dd = datum.split("-")
        datum = f"{dd}.{mm}.{yyyy}"

    lieferant = _extract_supplier(text)

    iban_match = re.search(
        r"(?im)IBAN\s*[:\-]?\s*([A-Z]{2}[0-9]{2}(?:[ \t]?[A-Z0-9]){8,32})",
        text,
    )
    if not iban_match:
        iban_match = re.search(
            r"\b([A-Z]{2}[0-9]{2}(?:\s?[0-9A-Z]{4}){2,7}(?:\s?[0-9A-Z]{1,4})?)\b",
            text,
        )
    iban = format_iban_grouped(iban_match.group(1)) if iban_match else ""

    nettobetrag = _extract_amount(
        text,
        [
            r"(?:zwischensumme\s+netto|nettobetrag|summe\s+netto|netto(?:summe)?)\s*[:\-]?\s*([0-9.\s]+,[0-9]{2})\s*(?:€|EUR)?",
            r"(?:nettobetrag|netto)\s*[:\-]?\s*([0-9]+(?:\.[0-9]{2})?)\s*(?:€|EUR)?",
        ],
    )

    mwst_rate_match = re.search(
        r"(?:mwst\.?|umsatzsteuer|ust\.?)\s*\(?(\d{1,2}(?:[.,]\d{1,2})?)\s*%",
        text,
        re.IGNORECASE,
    )
    mwst_satz = parse_german_number(mwst_rate_match.group(1), 19.0) if mwst_rate_match else 19.0

    mwst_betrag = _extract_amount(
        text,
        [
            r"(?:mwst\.?|umsatzsteuer|ust\.?)(?:\s*\(?\d{1,2}(?:[.,]\d{1,2})?\s*%\)?)?\s*[:\-]?\s*([0-9.\s]+,[0-9]{2})\s*(?:€|EUR)?",
            r"(?:mwst\.?|umsatzsteuer|ust\.?)(?:\s*\d{1,2}\s*%)?\s*[:\-]?\s*([0-9]+(?:\.[0-9]{2})?)\s*(?:€|EUR)?",
        ],
    )

    bruttobetrag = _extract_amount(
        text,
        [
            r"(?:gesamtbetrag\s*(?:\(brutto\))?|bruttobetrag|rechnungsbetrag|endbetrag|zahlbetrag|summe\s+brutto)\s*[:\-]?\s*([0-9.\s]+,[0-9]{2})\s*(?:€|EUR)?",
            r"(?:gesamtbetrag|bruttobetrag|brutto)\s*[:\-]?\s*([0-9]+(?:\.[0-9]{2})?)\s*(?:€|EUR)?",
        ],
    )

    zahlungsziel_match = re.search(
        r"(?im)^(?:zahlungsziel|zahlungsbedingungen|zahlbar)\s*[:\-]?\s*(.+)$",
        text,
    )
    if zahlungsziel_match:
        zahlungsziel = zahlungsziel_match.group(1).strip()
    else:
        days_match = re.search(r"(\d+\s*Tage\s*netto[^.\n]*)", text, re.IGNORECASE)
        zahlungsziel = days_match.group(1).strip() if days_match else "14 Tage netto"

    kategorie = _infer_category(text)

    return {
        "Rechnungsnummer": rechnungsnummer,
        "Datum": datum,
        "Lieferant": lieferant,
        "IBAN": iban,
        "Nettobetrag": nettobetrag,
        "MwSt_Satz": mwst_satz,
        "MwSt_Betrag": mwst_betrag,
        "Bruttobetrag": bruttobetrag,
        "Zahlungsziel": zahlungsziel,
        "Kategorie": kategorie,
    }


def _normalize_extracted_payload(raw: dict[str, Any]) -> dict[str, Any]:
    iban_val = str(raw.get("IBAN") or "").strip()
    return {
        "Rechnungsnummer": str(raw.get("Rechnungsnummer") or "").strip(),
        "Datum": str(raw.get("Datum") or "").strip(),
        "Lieferant": str(raw.get("Lieferant") or "").strip(),
        "IBAN": format_iban_grouped(iban_val) if iban_val else "",
        "Nettobetrag": parse_german_number(raw.get("Nettobetrag"), 0.0),
        "MwSt_Satz": parse_german_number(raw.get("MwSt_Satz"), 19.0),
        "MwSt_Betrag": parse_german_number(raw.get("MwSt_Betrag"), 0.0),
        "Bruttobetrag": parse_german_number(raw.get("Bruttobetrag"), 0.0),
        "Zahlungsziel": str(raw.get("Zahlungsziel") or "").strip(),
        "Kategorie": str(raw.get("Kategorie") or "Sonstiges").strip() or "Sonstiges",
    }


async def _extract_with_openai(text: str, api_key: str) -> dict[str, Any]:
    headers = {
        "Authorization": f"Bearer {api_key.strip()}",
        "Content-Type": "application/json",
    }
    body = {
        "model": "gpt-4o-mini",
        "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Belegtext:\n\n{text}"},
        ],
    }
    async with httpx.AsyncClient(timeout=25.0) as client:
        resp = await client.post(
            "https://api.openai.com/v1/chat/completions",
            headers=headers,
            json=body,
        )
    if resp.status_code >= 400:
        raise RuntimeError(
            f"OpenAI-API Fehler ({resp.status_code}): Bitte API-Key oder Kontingent prüfen."
        )
    content = resp.json()["choices"][0]["message"]["content"]
    parsed = json.loads(content)
    return _normalize_extracted_payload(parsed)


async def _extract_with_gemini(text: str, api_key: str) -> dict[str, Any]:
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-2.5-flash:generateContent?key={api_key.strip()}"
    )
    body = {
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [{"role": "user", "parts": [{"text": f"Belegtext:\n\n{text}"}]}],
        "generationConfig": {
            "temperature": 0,
            "responseMimeType": "application/json",
        },
    }
    async with httpx.AsyncClient(timeout=25.0) as client:
        resp = await client.post(url, json=body)
    if resp.status_code >= 400:
        raise RuntimeError(
            f"Gemini-API Fehler ({resp.status_code}): Bitte API-Key oder Kontingent prüfen."
        )
    candidates = resp.json().get("candidates", [])
    raw_text = candidates[0]["content"]["parts"][0]["text"]
    parsed = json.loads(raw_text)
    return _normalize_extracted_payload(parsed)


async def extract_invoice_fields(
    text: str,
    openai_api_key: str | None = None,
    gemini_api_key: str | None = None,
    preferred_provider: str | None = None,
) -> tuple[dict[str, Any], str]:
    """Run Live AI extraction when a key is available, otherwise Smart Demo Mode."""
    oa_key = (openai_api_key or os.getenv("OPENAI_API_KEY") or "").strip()
    gm_key = (gemini_api_key or os.getenv("GEMINI_API_KEY") or "").strip()
    provider = (preferred_provider or "auto").lower()

    if provider == "demo":
        return extract_smart_demo(text), "Smart Demo Mode"

    if provider == "openai" and oa_key:
        return await _extract_with_openai(text, oa_key), "Live AI (OpenAI)"
    if provider == "gemini" and gm_key:
        return await _extract_with_gemini(text, gm_key), "Live AI (Gemini)"

    if provider == "auto":
        if oa_key:
            return await _extract_with_openai(text, oa_key), "Live AI (OpenAI)"
        if gm_key:
            return await _extract_with_gemini(text, gm_key), "Live AI (Gemini)"

    return extract_smart_demo(text), "Smart Demo Mode"
