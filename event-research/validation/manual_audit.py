"""Build the sheet a person fills in to check the LLM.

python -m validation.manual_audit

Writes data/audited_filings/audit_sheet.csv. Running it again keeps every mark
already made. Fields the model left empty get a row too, because a missed fact is
as much an error as a wrong one.
"""
import shutil

import pandas as pd

from extraction import extraction_schema as schema
from extraction.filing_extractor import RAW, sample
from validation import extraction_metrics as metrics

SHEET = metrics.SHEET
MARKS = ["verdict", "correct_value", "comment"]


def _amount(f):
    low, high, value = f["low"], f["high"], f["value"]
    number = f"{value}" if value is not None else ""
    if low is not None and high is not None:
        number = f"{number} ({low} to {high})" if number else f"{low} to {high}"
    elif low is not None or high is not None:
        number = number or (f"at least {low}" if low is not None else f"at most {high}")
    return " ".join(x for x in (number, f["unit"], f["currency"]) if x)


def _safe(text):
    """A spreadsheet runs cells that start with = + - or @ as formulas."""
    text = "" if text is None else str(text)
    return "'" + text if text[:1] in "=+-@" and text else text


def rows_for(s, record, checks):
    base = {"ticker": s.ticker, "filing_date": s.filing_date, "accession": s.accession}
    blank = {"item": 0, "extracted": "", "period": "", "basis": "", "comparison": "", "description": "",
             "extraction_type": "", "source_text": ""}
    rows = []
    for name in ("reporting_period", "event_category", "guidance_direction", "novelty"):
        block = record[name]
        rows.append({**base, **blank, "field": name, "extracted": block["value"] or "",
                     "extraction_type": block.get("extraction_type") or "", "source_text": block["source_text"] or ""})
    for field in schema.FIELDS:
        items = record["facts"][field]
        if not items:
            rows.append({**base, **blank, "field": field})
        for i, f in enumerate(items or []):
            rows.append({**base, "field": field, "item": i, "extracted": _amount(f), "period": f["period"],
                         "basis": f["basis"] or "", "comparison": f["comparison"] or "",
                         "description": f["description"] or "", "extraction_type": f["extraction_type"],
                         "source_text": f["source_text"]})
    changes = record["guidance_magnitude"]
    if not changes:
        rows.append({**base, **blank, "field": "guidance_magnitude"})
    for i, c in enumerate(changes or []):
        was, now = f"{c['previous_low']} to {c['previous_high']}", f"{c['new_low']} to {c['new_high']}"
        rows.append({**base, **blank, "field": "guidance_magnitude", "item": i,
                     "extracted": f"{c['metric']}: was {was}, now {now} {c['unit'] or ''}".strip(),
                     "period": c["period"], "extraction_type": c["extraction_type"], "source_text": c["source_text"]})
    for row in rows:
        problem, sec, value = checks.get((s.accession, row["field"], row["item"]), ("", "", None))
        row["machine_check"] = problem or ("ok" if row["source_text"] else "")
        row["sec_check"] = f"{sec} ({value:.4g})" if sec else ""
        row["check_first"] = "yes" if problem or sec == "differs" else ""
        row["sec_link"], row["text_file"] = s.url, str((RAW / f"{s.accession}.txt").relative_to(metrics.ROOT))
    return rows


def build():
    table, broken = metrics.machine()
    checks = {(r.accession, r.field, r.item): (r.problem, r.sec_check, r.sec_value) for r in table.itertuples()}
    skip = {b["accession"] for b in broken}
    rows = [row for s in sample().itertuples() if s.accession not in skip
            for row in rows_for(s, metrics.load(s.accession), checks)]
    sheet = pd.DataFrame(rows)
    for column in ("extracted", "source_text", "description"):
        sheet[column] = sheet[column].map(_safe)
    sheet["item"] = sheet["item"].astype(str)
    key = ["accession", "field", "item"]
    if SHEET.exists():
        shutil.copy(SHEET, SHEET.with_suffix(".backup.csv"))
        old = pd.read_csv(SHEET, dtype=str, encoding="utf-8-sig").fillna("")[key + MARKS]
        sheet = sheet.merge(old, on=key, how="left").fillna("")
    else:
        for column in MARKS:
            sheet[column] = ""
    order = ["ticker", "filing_date", "field", "extracted", "period", "source_text", *MARKS, "check_first",
             "machine_check", "sec_check", "basis", "comparison", "description", "extraction_type",
             "sec_link", "text_file", "accession", "item"]
    SHEET.parent.mkdir(parents=True, exist_ok=True)
    sheet[order].to_csv(SHEET, index=False, encoding="utf-8-sig")
    print(f"{len(sheet)} rows, {(sheet.check_first == 'yes').sum()} to check first, {(sheet.verdict != '').sum()} already marked")
    for b in broken:
        print("not extracted:", b)


if __name__ == "__main__":
    build()
