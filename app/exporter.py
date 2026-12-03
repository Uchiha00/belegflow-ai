from __future__ import annotations

import csv
import io
from typing import Any

CATEGORY_ACCOUNTS: dict[str, str] = {
    "IT & Software": "4964",
    "Logistik & Versand": "4700",
    "Büroausstattung": "4930",
    "Beratung & Dienstleistung": "4950",
    "Telekommunikation": "4920",
    "Energie & Betrieb": "4240",
    "Sonstiges": "4980",
}


def _de_decimal(value: float) -> str:
    return f"{value:.2f}".replace(".", ",")


def _datev_date(datum: str) -> str:
    # Convert DD.MM.YYYY to DDMM (standard DATEV Belegdatum format) if possible
    parts = (datum or "").strip().split(".")
    if len(parts) == 3 and len(parts[0]) == 2 and len(parts[1]) == 2:
        return f"{parts[0]}{parts[1]}"
    return datum or ""


def _bu_schluessel(mwst_satz: float) -> str:
    if abs(mwst_satz - 19.0) < 0.01:
        return "9"
    if abs(mwst_satz - 7.0) < 0.01:
        return "8"
    return ""


def build_datev_csv(invoices: list[dict[str, Any]]) -> bytes:
    """Generate a semicolon-delimited UTF-8-BOM CSV in DATEV-compatible structure."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";", quoting=csv.QUOTE_MINIMAL)

    writer.writerow(
        [
            "Umsatz (ohne Soll/Haben-Kz)",
            "Soll/Haben-Kennzeichen",
            "WKZ Umsatz",
            "Konto",
            "Gegenkonto (ohne BU-Schlüssel)",
            "BU-Schlüssel",
            "Belegdatum",
            "Belegfeld 1",
            "Buchungstext",
            "Nettobetrag",
            "MwSt-Satz (%)",
            "MwSt-Betrag",
            "IBAN",
            "Zahlungsziel",
            "Kategorie",
            "Status",
            "Prüfhinweise",
        ]
    )

    for inv in invoices:
        kategorie = inv.get("kategorie") or "Sonstiges"
        konto = CATEGORY_ACCOUNTS.get(kategorie, "4980")
        mwst_satz = float(inv.get("mwst_satz") or 0.0)
        warnings_text = " | ".join(inv.get("warnings") or [])

        writer.writerow(
            [
                _de_decimal(float(inv.get("bruttobetrag") or 0.0)),
                "S",
                "EUR",
                konto,
                "70000",
                _bu_schluessel(mwst_satz),
                _datev_date(str(inv.get("datum") or "")),
                inv.get("rechnungsnummer") or "",
                f"{inv.get('lieferant') or ''} ({kategorie})",
                _de_decimal(float(inv.get("nettobetrag") or 0.0)),
                _de_decimal(mwst_satz),
                _de_decimal(float(inv.get("mwst_betrag") or 0.0)),
                inv.get("iban") or "",
                inv.get("zahlungsziel") or "",
                kategorie,
                inv.get("status") or "",
                warnings_text,
            ]
        )

    # UTF-8 with BOM ensures seamless opening in German Microsoft Excel & DATEV tools
    return ("\ufeff" + buffer.getvalue()).encode("utf-8")
