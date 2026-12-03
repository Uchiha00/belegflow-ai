# BelegFlow AI — KI-Rechnungsprüfung & DATEV-Export

> **DE:** Automatisierte Erfassung, Plausibilitätsprüfung (IBAN MOD-97, MwSt-Rechnung, Duplikate) und DATEV-konformer CSV-Export für deutsche Eingangsrechnungen.  
> **EN:** AI-powered German invoice extraction, business-rule validation (ISO-13616 MOD-97 IBAN, VAT math, duplicate checks), SQLite ledger, and DATEV-compatible CSV export.

---

## Business Problem / Geschäftsnutzen

- **Problem:** Finance and operations teams spend significant manual effort re-typing PDF/text invoices, verifying German VAT math (`Netto + MwSt = Brutto`), validating supplier IBAN checksums, catching duplicate invoice numbers, and formatting accounting exports.
- **Lösung / Solution:** BelegFlow AI extracts all 10 mandatory invoice fields in seconds, flags calculation, tax-rate, IBAN, or duplicate anomalies before approval, and exports clean Semicolon/UTF-8-BOM CSV files ready for DATEV workflows.

---

## Tech Stack

- **Backend:** `Python`, `FastAPI`, `Uvicorn`, `Pydantic`, `pypdf`
- **Database:** `SQLite` (`invoices.db`, auto-created & seeded on first run)
- **Frontend:** `Vanilla JS`, HTML5, CSS3 (served directly by FastAPI under `/static`)
- **AI Engine:** **Smart Demo Mode** (zero-config deterministic regex & heuristic extractor) + optional **OpenAI (`OPENAI_API_KEY`)** / **Gemini (`GEMINI_API_KEY`)** live LLM extraction

---

## Key Features / Funktionsumfang

- **Flexible Invoice Ingestion (`.pdf`, `.txt` & Raw Text):** Drag-and-drop file upload with `pypdf` text extraction (including fallback parser) or direct text paste.
- **3 One-Click German Sample Invoices:** Dresden IT supplier, Saxony logistics carrier, and a deliberately flawed invoice demonstrating automatic IBAN & VAT error detection.
- **10 Structured Fields Extracted:** `Rechnungsnummer`, `Datum`, `Lieferant`, `IBAN`, `Nettobetrag`, `MwSt_Satz`, `MwSt_Betrag`, `Bruttobetrag`, `Zahlungsziel`, `Kategorie`.
- **Automated Business-Rule Validation:**
  - Arithmetic verification (`Netto + MwSt == Brutto`) and tax-rate plausibility check (`0%`, `7%`, `19%`)
  - ISO-13616 IBAN length & **MOD-97** checksum verification
  - Duplicate detection against existing invoice numbers in SQLite
- **Approval Workflow & DATEV CSV Export:** Live KPI bar, status transitions (`Geprüft`, `Freigegeben`, `Klärungsbedarf`), search/filtering, and 1-click DATEV-formatted CSV download (`;`-delimited, UTF-8 BOM).

---

## Quickstart / Schnellstart (macOS & Linux)

```bash
chmod +x start.sh
./start.sh
```

Open in browser / Im Browser öffnen: **http://localhost:8001**

### Optional: Live LLM Mode (OpenAI / Gemini)

```bash
export OPENAI_API_KEY="sk-..."
# or / oder:
export GEMINI_API_KEY="AIza..."

./start.sh
```

API keys can also be entered directly in the in-app settings modal without restarting the server.

---

## Project Structure & API

```text
ai-invoice-automator/
├── app/
│   ├── main.py         # FastAPI app, routes & static serving
│   ├── extractor.py    # PDF/text parsing, Smart Demo Mode & OpenAI/Gemini calls
│   ├── validator.py    # MOD-97 IBAN, VAT math & duplicate validation
│   ├── exporter.py     # DATEV-compatible UTF-8-BOM CSV generator
│   ├── database.py     # SQLite schema, CRUD & initial seed data
│   └── samples.py      # 3 German sample invoices
├── static/             # Vanilla JS / HTML / CSS UI
├── requirements.txt
└── start.sh            # Launches http://localhost:8001
```

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Service status & configured LLM env keys |
| `GET` | `/api/samples` | Built-in German demo invoices |
| `POST` | `/api/extract` | Extract & validate fields from raw text |
| `POST` | `/api/extract-file` | Extract & validate fields from uploaded `.pdf`/`.txt` |
| `POST` | `/api/validate` | Run business-rule validation on edited fields |
| `GET` / `POST` | `/api/invoices` | List or persist invoices in SQLite |
| `PATCH` | `/api/invoices/{id}/status` | Update approval status |
| `DELETE` | `/api/invoices/{id}` | Delete an invoice record |
| `GET` | `/api/export/csv` | Download DATEV-compatible CSV |
