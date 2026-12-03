from __future__ import annotations

import re
from typing import Any

from app.database import invoice_number_exists

# Standard ISO 13616 IBAN lengths for common European countries
IBAN_LENGTHS: dict[str, int] = {
    "DE": 22,
    "AT": 20,
    "CH": 21,
    "NL": 18,
    "FR": 27,
    "PL": 28,
    "CZ": 24,
    "IT": 27,
    "ES": 24,
    "BE": 16,
    "LU": 20,
    "GB": 22,
}


def format_eur_de(amount: float) -> str:
    formatted = f"{abs(amount):,.2f}"
    # Convert 1,234.56 -> 1.234,56
    return formatted.replace(",", "X").replace(".", ",").replace("X", ".") + " €"


def normalize_iban(iban: str) -> str:
    return re.sub(r"\s+", "", iban or "").upper()


def format_iban_grouped(iban: str) -> str:
    clean = normalize_iban(iban)
    return " ".join(clean[i : i + 4] for i in range(0, len(clean), 4))


def _iban_mod97_valid(clean_iban: str) -> bool:
    if not re.match(r"^[A-Z]{2}[0-9]{2}[A-Z0-9]+$", clean_iban):
        return False
    rearranged = clean_iban[4:] + clean_iban[:4]
    numeric_str = "".join(
        str(ord(ch) - 55) if ch.isalpha() else ch for ch in rearranged
    )
    remainder = 0
    for ch in numeric_str:
        remainder = (remainder * 10 + int(ch)) % 97
    return remainder == 1


def validate_invoice(
    data: dict[str, Any],
    exclude_id: int | None = None,
) -> list[str]:
    warnings: list[str] = []

    rechnungsnummer = str(data.get("Rechnungsnummer") or data.get("rechnungsnummer") or "").strip()
    lieferant = str(data.get("Lieferant") or data.get("lieferant") or "").strip()
    iban_raw = str(data.get("IBAN") or data.get("iban") or "").strip()

    netto = float(data.get("Nettobetrag") if "Nettobetrag" in data else data.get("nettobetrag", 0.0) or 0.0)
    mwst_satz = float(data.get("MwSt_Satz") if "MwSt_Satz" in data else data.get("mwst_satz", 19.0) or 0.0)
    mwst_betrag = float(data.get("MwSt_Betrag") if "MwSt_Betrag" in data else data.get("mwst_betrag", 0.0) or 0.0)
    brutto = float(data.get("Bruttobetrag") if "Bruttobetrag" in data else data.get("bruttobetrag", 0.0) or 0.0)

    if not rechnungsnummer:
        warnings.append("Pflichtfeld fehlt: Keine Rechnungsnummer erkannt.")
    elif invoice_number_exists(rechnungsnummer, exclude_id=exclude_id):
        warnings.append("Doppelte Rechnungsnummer erkannt")

    if not lieferant:
        warnings.append("Pflichtfeld fehlt: Lieferantenname nicht erkannt.")

    # Check Netto + MwSt == Brutto
    expected_brutto = round(netto + mwst_betrag, 2)
    diff_brutto = round(brutto - expected_brutto, 2)
    if brutto <= 0:
        warnings.append("Ungültiger Bruttobetrag: Wert ist 0,00 € oder negativ.")
    elif abs(diff_brutto) > 0.02:
        warnings.append(
            f"Rechenfehler: Brutto weicht um {format_eur_de(diff_brutto)} ab "
            f"(erwartet {format_eur_de(expected_brutto)})"
        )

    # Check MwSt rate plausibility
    if netto > 0 and mwst_satz > 0:
        expected_mwst = round(netto * (mwst_satz / 100.0), 2)
        diff_mwst = round(mwst_betrag - expected_mwst, 2)
        if abs(diff_mwst) > 0.05:
            warnings.append(
                f"Steuerabweichung: MwSt. ({mwst_satz:g}%) müsste {format_eur_de(expected_mwst)} "
                f"betragen (Abweichung {format_eur_de(diff_mwst)})"
            )

    # Check IBAN format & length
    clean_iban = normalize_iban(iban_raw)
    if not clean_iban:
        warnings.append("Fehlende IBAN: Keine Bankverbindung im Beleg gefunden.")
    else:
        country = clean_iban[:2]
        expected_len = IBAN_LENGTHS.get(country)
        if not re.match(r"^[A-Z]{2}[0-9]{2}[A-Z0-9]+$", clean_iban):
            warnings.append("Ungültiges IBAN-Format: Aufbau entspricht nicht ISO 13616.")
        elif expected_len and len(clean_iban) != expected_len:
            warnings.append(
                f"Ungültige IBAN-Länge: {len(clean_iban)} statt {expected_len} Zeichen ({country}-IBAN)"
            )
        elif not expected_len and not (15 <= len(clean_iban) <= 34):
            warnings.append(
                f"Ungültige IBAN-Länge: {len(clean_iban)} Zeichen (zulässig: 15–34)"
            )
        elif not _iban_mod97_valid(clean_iban):
            warnings.append("IBAN-Prüfsumme ungültig (MOD-97-Prüfung fehlgeschlagen).")

    return warnings
