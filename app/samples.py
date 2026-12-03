from __future__ import annotations

SAMPLE_INVOICES = [
    {
        "id": "dresden_it",
        "label": "IT-Lieferant Dresden",
        "badge": "Konform",
        "description": "ElbeCloud IT-Systemhaus GmbH – Cloud- & Security-Rechnung",
        "text": """ElbeCloud IT-Systemhaus GmbH
Königsbrücker Straße 74 | 01099 Dresden
USt-IdNr.: DE298451203 | Tel.: 0351 8894-200

RECHNUNG

Rechnungsnummer: RE-2026-1048
Rechnungsdatum: 18.11.2026
Kunden-Nr.: KD-4091
Kategorie: IT & Software

Leistungsbeschreibung:
1x Managed Cloud-Infrastruktur & Firewall-Cluster (November 2026)     1.850,00 €
1x Monatliches IT-Security-Audit & Backup-Monitoring                   600,00 €

Nettobetrag:        2.450,00 €
MwSt. 19%:            465,50 €
Gesamtbetrag (Brutto): 2.915,50 €

Zahlungsziel: 14 Tage netto (zahlbar bis 02.12.2026)
Bankverbindung: Ostsächsische Sparkasse Dresden
IBAN: DE89 3704 0044 0532 0130 00
BIC: OSDDDE81XXX

Vielen Dank für Ihren Auftrag!""",
    },
    {
        "id": "logistics",
        "label": "Logistik-Dienstleister",
        "badge": "Konform",
        "description": "SachsenTrans Spedition AG – Lieferschein & Frachtabrechnung",
        "text": """SachsenTrans Spedition & Logistik AG
Am Güterbahnhof 12, 04158 Leipzig
Handelsregister: Amtsgericht Leipzig HRB 18422

LIEFERSCHEIN / FRACHTRECHNUNG

Belegnummer: LS-2026-7731
Datum: 24.11.2026
Kategorie: Logistik & Versand

Transportleistung:
Route: Dresden Werk II -> Verteilzentrum München Süd
4x Europaletten Stückgut inkl. Ladekran & Avisierung                  740,00 €
1x Maut- & Treibstoffzuschlag gemäß Tarif                              150,00 €

Zwischensumme Netto:   890,00 €
Umsatzsteuer 19%:      169,10 €
Bruttobetrag:        1.059,10 €

Zahlungsbedingungen: 30 Tage netto (bis 24.12.2026)
Empfängerkonto: Commerzbank Leipzig
IBAN: DE44 5001 0517 5407 3249 31""",
    },
    {
        "id": "discrepancy",
        "label": "Fehlerhafter Beleg",
        "badge": "Warnung",
        "description": "BüroWelt Sachsen KG – Mit Rechenfehler & falscher IBAN-Länge",
        "text": """BüroWelt Sachsen KG
Straße der Nationen 51, 09111 Chemnitz

RECHNUNG

Rechnungs-Nr.: RE-2026-3309
Datum: 27.11.2026
Kategorie: Büroausstattung

Positionen:
2x Ergonomischer Bürostuhl ProLine                                    920,00 €
1x USB-C Dockingstation & Monitorarm                                   280,00 €

Nettobetrag:        1.200,00 €
MwSt. 19 %:           228,00 €
Bruttobetrag:       1.440,00 €

Zahlungsziel: Sofort fällig ohne Abzug
Bankverbindung: Volksbank Chemnitz
IBAN: DE27 1007 7777 0209 29""",
    },
]


def get_samples() -> list[dict[str, str]]:
    return SAMPLE_INVOICES
