"""Score the extractions, first by machine and then from the human audit.

Machine checks catch bad quotes, bad units and numbers that disagree with the SEC's
XBRL data. They cannot catch a fact the model missed, or a real number put in the
wrong field. Only the human audit can.
"""
import json

import pandas as pd

from eventkit import grade
from extraction import extraction_schema as schema
from extraction.filing_extractor import DONE, RAW, ROOT, check, sample

SHEET = ROOT / "data" / "audited_filings" / "audit_sheet.csv"
SCALE = {"one": 1, "thousand": 1e3, "million": 1e6, "billion": 1e9}
VERDICTS = ["correct", "wrong_value", "wrong_unit", "wrong_period", "wrong_label", "unsupported", "missed"]


def load(accession):
    return json.loads((DONE / f"{accession}.json").read_text(encoding="utf-8"))


def _rounding(value):
    """Half of the last printed digit: 6.8 may stand for anything from 6.75 to 6.85."""
    text = repr(float(value))
    places = 0 if text.endswith(".0") else len(text.split(".")[1])
    return 0.5 * 10 ** -places


def against_xbrl(record, cik, period_end):
    """{(field, position): (verdict, SEC value)} for GAAP figures the SEC data covers."""
    end = pd.to_datetime(period_end or record["reporting_period"].get("period_end"), errors="coerce")
    if pd.isna(end):
        return {}
    book = grade.facts(cik)

    def pick(tags, additive=True):
        found = [grade.quarter_value(book[t], end, additive) for t in tags if t in book]
        return [v for v in found if v is not None]

    revenue = pick(grade.REVENUE)
    share = lambda tag: [100 * p / r for p in pick([tag]) for r in revenue if r]
    truth = {
        "revenue_actual": revenue,
        "eps_actual": pick(["EarningsPerShareDiluted"], False),
        "gross_margin_actual": share("GrossProfit"),
        "operating_margin_actual": share("OperatingIncomeLoss"),
    }
    out = {}
    for field, i, fact in schema.facts(record):
        known = truth.get(field)
        if not known or fact["basis"] == "non-GAAP" or fact["low"] is not None:
            continue
        scale = SCALE.get(fact["unit"], 1)
        # Fourth quarters are full year less nine months, so rounding can add up to about $1 million.
        extra = 0.05 if "margin" in field else 1e6 if field == "revenue_actual" else 0
        slack = _rounding(fact["value"]) * scale * 1.02 + extra
        good = any(abs(fact["value"] * scale - t) <= slack for t in known)
        out[(field, i)] = ("match" if good else "differs", known[0] / scale)
    return out


def machine():
    """One row per extracted number, with its automatic results."""
    rows, broken = [], []
    for s in sample().itertuples():
        shape = check(s.accession)
        if shape:
            broken.append({"ticker": s.ticker, "accession": s.accession, "problem": "; ".join(shape)})
            continue
        record = load(s.accession)
        problems = {}
        for field, i, why in schema.check_content(record, (RAW / f"{s.accession}.txt").read_text(encoding="utf-8")):
            problems.setdefault((field, i), []).append(why)
        book = against_xbrl(record, s.cik, s.period_end if isinstance(s.period_end, str) else None)
        places = [(f, i) for f, i, _ in schema.facts(record)]
        places += [k for k in problems if k not in places]
        for place in places:
            verdict, value = book.get(place, ("", None))
            rows.append({"accession": s.accession, "ticker": s.ticker, "field": place[0], "item": place[1],
                         "problem": "; ".join(problems.get(place, [])), "sec_check": verdict, "sec_value": value})
    return pd.DataFrame(rows, columns=["accession", "ticker", "field", "item", "problem", "sec_check", "sec_value"]), broken


def human():
    """Per-field precision and recall from the rows somebody has marked. None if there are none.

    precision = right / everything the model gave.  recall = right / everything there was to find.
    A blank field marked "correct" means it really was absent, and counts toward neither.
    """
    if not SHEET.exists():
        return None
    sheet = pd.read_csv(SHEET, dtype=str, encoding="utf-8-sig").fillna("")
    sheet["verdict"] = sheet.verdict.str.strip().str.lower()
    unknown = sorted(set(sheet.verdict) - set(VERDICTS) - {""})
    if unknown:
        raise SystemExit(f"Unknown verdicts in the audit sheet: {unknown}. Use one of {VERDICTS}.")
    done = sheet[sheet.verdict != ""]
    if done.empty:
        return None
    rows = []
    for field, part in done.groupby("field"):
        given = part[(part.extracted != "") & (part.verdict != "missed")]
        right = int((given.verdict == "correct").sum())
        missed = int((part.verdict == "missed").sum())
        wrong = len(given) - right
        rows.append({
            "field": field, "checked": len(part), "right": right, "wrong": wrong, "missed": missed,
            "precision": right / len(given) if len(given) else None,
            "recall": right / (right + wrong + missed) if right + wrong + missed else None,
        })
    return {"rows_done": len(done), "rows_total": len(sheet), "by_field": pd.DataFrame(rows),
            "errors": done[~done.verdict.isin(["correct"])]}
