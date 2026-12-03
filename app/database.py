from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DB_PATH = Path(__file__).resolve().parent.parent / "invoices.db"

VALID_STATUSES = ("Geprüft", "Freigegeben", "Klärungsbedarf")


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS invoices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                rechnungsnummer TEXT NOT NULL,
                datum TEXT NOT NULL,
                lieferant TEXT NOT NULL,
                iban TEXT DEFAULT '',
                nettobetrag REAL NOT NULL DEFAULT 0.0,
                mwst_satz REAL NOT NULL DEFAULT 19.0,
                mwst_betrag REAL NOT NULL DEFAULT 0.0,
                bruttobetrag REAL NOT NULL DEFAULT 0.0,
                zahlungsziel TEXT DEFAULT '',
                kategorie TEXT DEFAULT 'Sonstiges',
                status TEXT NOT NULL DEFAULT 'Geprüft',
                warnings_json TEXT NOT NULL DEFAULT '[]',
                extraction_mode TEXT NOT NULL DEFAULT 'Smart Demo Mode',
                raw_text TEXT DEFAULT '',
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS app_meta (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
            """
        )
        seeded = conn.execute(
            "SELECT value FROM app_meta WHERE key = 'initial_seed_done'"
        ).fetchone()
        if not seeded:
            _seed_initial_records(conn)
            conn.execute(
                "INSERT INTO app_meta (key, value) VALUES ('initial_seed_done', '1')"
            )
        conn.commit()


def _seed_initial_records(conn: sqlite3.Connection) -> None:
    now = datetime.now(timezone.utc).isoformat()
    initial_rows = [
        (
            "ELB-2026-0914",
            "04.11.2026",
            "DresdenCloud Hosting GmbH",
            "DE89 3704 0044 0532 0130 00",
            1480.00,
            19.0,
            281.20,
            1761.20,
            "14 Tage netto (18.11.2026)",
            "IT & Software",
            "Freigegeben",
            json.dumps([], ensure_ascii=False),
            "Smart Demo Mode",
            "Historischer Beleg: Monatliches Managed-Kubernetes-Cluster Dresden.",
            now,
        ),
        (
            "FRT-2026-4410",
            "11.11.2026",
            "Mitteldeutschland Kurier GmbH",
            "DE44 5001 0517 5407 3249 31",
            620.00,
            19.0,
            117.80,
            737.80,
            "30 Tage netto (11.12.2026)",
            "Logistik & Versand",
            "Geprüft",
            json.dumps([], ensure_ascii=False),
            "Smart Demo Mode",
            "Historischer Beleg: Express-Spedition Sachsen-Bayern.",
            now,
        ),
    ]
    conn.executemany(
        """
        INSERT INTO invoices (
            rechnungsnummer, datum, lieferant, iban,
            nettobetrag, mwst_satz, mwst_betrag, bruttobetrag,
            zahlungsziel, kategorie, status, warnings_json,
            extraction_mode, raw_text, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        initial_rows,
    )


def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    data = dict(row)
    try:
        data["warnings"] = json.loads(data.pop("warnings_json", "[]"))
    except json.JSONDecodeError:
        data["warnings"] = []
    return data


def list_invoices(
    status: str | None = None,
    search: str | None = None,
) -> list[dict[str, Any]]:
    query = "SELECT * FROM invoices WHERE 1=1"
    params: list[Any] = []
    if status and status in VALID_STATUSES:
        query += " AND status = ?"
        params.append(status)
    if search and search.strip():
        like = f"%{search.strip()}%"
        query += (
            " AND (rechnungsnummer LIKE ? OR lieferant LIKE ? OR kategorie LIKE ? OR iban LIKE ?)"
        )
        params.extend([like, like, like, like])
    query += " ORDER BY id DESC"

    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
    return [_row_to_dict(row) for row in rows]


def get_invoice(invoice_id: int) -> dict[str, Any] | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM invoices WHERE id = ?", (invoice_id,)
        ).fetchone()
    return _row_to_dict(row) if row else None


def invoice_number_exists(rechnungsnummer: str, exclude_id: int | None = None) -> bool:
    normalized = rechnungsnummer.strip().lower()
    if not normalized:
        return False
    with get_connection() as conn:
        if exclude_id is not None:
            row = conn.execute(
                "SELECT 1 FROM invoices WHERE LOWER(TRIM(rechnungsnummer)) = ? AND id != ? LIMIT 1",
                (normalized, exclude_id),
            ).fetchone()
        else:
            row = conn.execute(
                "SELECT 1 FROM invoices WHERE LOWER(TRIM(rechnungsnummer)) = ? LIMIT 1",
                (normalized,),
            ).fetchone()
    return row is not None


def create_invoice(payload: dict[str, Any]) -> dict[str, Any]:
    now = datetime.now(timezone.utc).isoformat()
    warnings_json = json.dumps(payload.get("warnings", []), ensure_ascii=False)
    status = payload.get("status")
    if status not in VALID_STATUSES:
        status = "Klärungsbedarf" if payload.get("warnings") else "Geprüft"

    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO invoices (
                rechnungsnummer, datum, lieferant, iban,
                nettobetrag, mwst_satz, mwst_betrag, bruttobetrag,
                zahlungsziel, kategorie, status, warnings_json,
                extraction_mode, raw_text, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(payload.get("rechnungsnummer", "")).strip(),
                str(payload.get("datum", "")).strip(),
                str(payload.get("lieferant", "")).strip(),
                str(payload.get("iban", "")).strip(),
                float(payload.get("nettobetrag", 0.0)),
                float(payload.get("mwst_satz", 19.0)),
                float(payload.get("mwst_betrag", 0.0)),
                float(payload.get("bruttobetrag", 0.0)),
                str(payload.get("zahlungsziel", "")).strip(),
                str(payload.get("kategorie", "Sonstiges")).strip() or "Sonstiges",
                status,
                warnings_json,
                str(payload.get("extraction_mode", "Smart Demo Mode")).strip(),
                str(payload.get("raw_text", "")),
                now,
            ),
        )
        new_id = cursor.lastrowid
        conn.commit()
    created = get_invoice(int(new_id))
    assert created is not None
    return created


def update_invoice_status(invoice_id: int, status: str) -> dict[str, Any] | None:
    if status not in VALID_STATUSES:
        raise ValueError(f"Ungültiger Status: {status}")
    with get_connection() as conn:
        cursor = conn.execute(
            "UPDATE invoices SET status = ? WHERE id = ?",
            (status, invoice_id),
        )
        conn.commit()
        if cursor.rowcount == 0:
            return None
    return get_invoice(invoice_id)


def delete_invoice(invoice_id: int) -> bool:
    with get_connection() as conn:
        cursor = conn.execute("DELETE FROM invoices WHERE id = ?", (invoice_id,))
        conn.commit()
        return cursor.rowcount > 0


def get_kpis() -> dict[str, Any]:
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM invoices").fetchall()

    total_brutto = 0.0
    total_netto = 0.0
    checked_count = 0
    approved_count = 0
    clarification_count = 0
    warning_count = 0

    for row in rows:
        total_brutto += float(row["bruttobetrag"] or 0.0)
        total_netto += float(row["nettobetrag"] or 0.0)
        status = row["status"]
        if status == "Geprüft":
            checked_count += 1
        elif status == "Freigegeben":
            approved_count += 1
        elif status == "Klärungsbedarf":
            clarification_count += 1
        try:
            warnings = json.loads(row["warnings_json"] or "[]")
            if warnings:
                warning_count += 1
        except json.JSONDecodeError:
            pass

    return {
        "total_invoices": len(rows),
        "total_brutto": round(total_brutto, 2),
        "total_netto": round(total_netto, 2),
        "checked_count": checked_count + approved_count,
        "approved_count": approved_count,
        "clarification_count": clarification_count,
        "warning_count": warning_count,
    }
