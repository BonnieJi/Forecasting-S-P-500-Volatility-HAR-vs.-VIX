"""Combine automated extraction checks with a separate, AI-assisted source review.

The user's manual audit sheet is read only. Review judgments are never written back to it.
"""
import sys

sys.dont_write_bytecode = True

import hashlib
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

from eventkit import extract, sec
from extraction import extraction_schema as schema
from validation import extraction_metrics as metrics

ROOT = Path(__file__).resolve().parents[1]


def normalize(direction):
    return "reaffirmed" if direction == "maintained" else direction


def literal(quote, text):
    if not quote:
        return None
    pieces = [p.strip() for p in re.split(r"\s*(?:\.\.\.|…)\s*", quote) if p.strip()]
    return all(p in text for p in pieces)


def unit_context(text, quote):
    """Find the nearest preceding table-unit statement for a quoted table row."""
    if not quote:
        return None
    first = re.split(r"\s*(?:\.\.\.|…)\s*", quote)[0].strip()
    pos = text.find(first)
    if pos < 0:
        return None
    before = text[max(0, pos - 6000):pos + len(first)]
    hits = list(re.finditer(
        r"(?i)(?:in|\$)\s*(?:millions|thousands|billions)|\((?:dollars|amounts)?[^)\n]{0,30}(?:millions|thousands)[^)\n]{0,40}\)",
        before))
    return hits[-1].group(0) if hits else None


def run(review):
    sample = pd.read_csv(ROOT / "data" / "sample_40.csv", dtype=str)
    sheet = pd.read_csv(ROOT / "data" / "audited_filings" / "audit_sheet.csv",
                        dtype=str, encoding="utf-8-sig", keep_default_na=False)
    events = pd.DataFrame(json.loads((ROOT / "out" / "events.json").read_text()))
    reviewed = {f["accession"]: f for f in review["filings"]}
    if set(reviewed) != set(sample.accession) or len(review["filings"]) != len(sample):
        raise ValueError("The source review must cover each of the 40 sampled filings exactly once.")

    numeric, filings, issues = [], [], []
    for s in sample.itertuples(index=False):
        acc = s.accession
        rec = json.loads((ROOT / "data" / "extracted_filings" / f"{acc}.json").read_text())
        path = ROOT / "data" / "raw_filings" / f"{acc}.txt"
        text = path.read_text(encoding="utf-8")
        rv = reviewed[acc]
        problems = {}
        for field, i, why in schema.check_content(rec, text):
            problems.setdefault((field, i), []).append(why)
        cache = sec.CACHE / "facts" / f"{int(s.cik)}.json.gz"
        xbrl = metrics.against_xbrl(rec, s.cik, s.period_end if isinstance(s.period_end, str) else None) if cache.exists() else {}

        known = {(f, i) for f, i, _ in schema.facts(rec)}
        for issue in rv.get("numeric_issues", []):
            issues.append({"accession": acc, "ticker": s.ticker, "filing_date": s.filing_date, **issue})

        for field, i, fact in schema.facts(rec):
            own = [x for x in rv.get("numeric_issues", []) if x.get("field") == field and x.get("item") == i]
            sev = {x.get("severity") for x in own}
            verdict = "error" if "error" in sev else "uncertain" if "uncertain" in sev else "minor_issue" if "minor" in sev else "no_error_found"
            sec_verdict, sec_value = xbrl.get((field, i), ("", None))
            manual = sheet[(sheet.accession == acc) & (sheet.field == field) & (sheet.item == str(i))]
            numeric.append({
                "accession": acc, "ticker": s.ticker, "filing_date": s.filing_date,
                "field": field, "item": i, "value": fact["value"], "low": fact["low"], "high": fact["high"],
                "unit": fact["unit"], "currency": fact["currency"], "period": fact["period"],
                "reporting_period": rec["reporting_period"]["value"],
                "actual_or_guidance": "guidance" if field.endswith("_guidance") else (
                    "actual" if field.endswith("_actual") or field.endswith("_change") else "orders_or_backlog"),
                "basis": fact["basis"], "comparison": fact["comparison"],
                "extraction_type": fact["extraction_type"],
                "source_text": fact["source_text"],
                "literal_quote_match": literal(fact["source_text"], text),
                "normalized_quote_match": schema.quoted(fact["source_text"], schema.squash(text)),
                "nearest_unit_context": unit_context(text, fact["source_text"]),
                "automated_problems": "; ".join(problems.get((field, i), [])),
                "xbrl_check": sec_verdict, "xbrl_value": sec_value,
                "review_verdict": verdict,
                "review_explanation": " | ".join(x["explanation"] for x in own),
                "existing_manual_verdict": manual.verdict.iloc[0] if len(manual) else "",
                "extraction_confidence": rec["extraction_confidence"],
            })
        for x in rv.get("numeric_issues", []):
            if (x.get("field"), x.get("item")) not in known and x.get("field") != "guidance_magnitude":
                raise ValueError(f"Review refers to unknown fact: {acc} {x}")

        ev = events[events.accession == acc].iloc[0]
        docs = json.loads(__import__("gzip").open(sec.CACHE / "filings" / f"{acc}.json.gz", "rt", encoding="utf-8").read())["documents"]
        q = extract.rule_extract({"form": ev.form, "items": ev["items"]}, "\n".join(d["html"] for d in docs), set())
        det = ev.guidance_direction if isinstance(ev.guidance_direction, str) else None
        llm = rec["guidance_direction"]["value"]
        det_norm = normalize(det)
        llm_norm = normalize(llm)
        # Previous comparison: a missing deterministic label and an unclear/undisclosed LLM label both mean no stated change.
        both_unstated = det is None and llm in ("unclear", "not_disclosed")
        row = {
            "accession": acc, "ticker": s.ticker, "filing_date": s.filing_date, "stage": ev.stage,
            "source_text_hash_matches": hashlib.sha256(path.read_bytes()).hexdigest() == s.text_sha256,
            "shape_problems": "; ".join(schema.check_shape(rec)),
            "extraction_confidence": rec["extraction_confidence"],
            "llm_guidance": llm, "llm_guidance_type": rec["guidance_direction"].get("extraction_type"),
            "deterministic_guidance": det if det is not None else "not_found",
            "deterministic_disagreement": not (both_unstated or det_norm == llm_norm),
            "llm_novelty": rec["novelty"]["value"],
            "deterministic_text_novelty": ev.event_novelty,
            "llm_event_category": rec["event_category"]["value"],
            "deterministic_event_type": q["event_type"] if q else None,
            "deterministic_tone": q["tone"] if q else None,
            "llm_tone": "not_in_llm_schema",
        }
        for k, v in rv.items():
            if k in ("accession", "ticker", "filing_date", "numeric_issues", "extraction_confidence"):
                continue
            key = "review_" + k if k in row else k
            row[key] = json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v
        row["guidance_quote_found"] = (
            schema.quoted(rv["guidance_quote"], schema.squash(text)) if rv.get("guidance_quote") else None)
        filings.append(row)

    numeric = pd.DataFrame(numeric)
    filings = pd.DataFrame(filings)
    issues = pd.DataFrame(issues, columns=["accession", "ticker", "filing_date", "field", "item",
                                           "dimension", "severity", "explanation", "quote"])
    complete = pd.DataFrame(review["completeness"])
    lookup = sample.set_index("accession")
    complete.insert(1, "ticker", complete.accession.map(lookup.ticker))
    complete.insert(2, "filing_date", complete.accession.map(lookup.filing_date))
    complete["quote_found"] = [
        schema.quoted(r.quote, schema.squash((ROOT / "data" / "raw_filings" / f"{r.accession}.txt").read_text()))
        if isinstance(r.quote, str) and r.quote else False for r in complete.itertuples()]

    manual = {
        "rows": len(sheet),
        "completed_verdicts": int((sheet.verdict.str.strip() != "").sum()),
        "correct_value_entries": int((sheet.correct_value.str.strip() != "").sum()),
        "comments": int((sheet.comment.str.strip() != "").sum()),
        "verdict_counts": sheet.verdict.replace("", "(blank)").value_counts().to_dict(),
    }
    return numeric, filings, issues, complete, manual
