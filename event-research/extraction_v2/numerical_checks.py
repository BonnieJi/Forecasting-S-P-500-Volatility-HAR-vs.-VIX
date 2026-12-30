"""Read-only consistency checks for the existing numerical extraction."""
import sys

sys.dont_write_bytecode = True

import re
from collections import Counter

from extraction import extraction_schema as old
from extraction_v2.sources import DATA, ROOT, manifest, read_json, write_new


def period_type(period):
    p = (period or "").lower()
    if re.search(r"\bby 20\d\d\b|long.term|medium.term", p):
        return "long_term"
    if re.search(r"\bq[1-4]\b|quarter|three.months|thirteen.weeks?|13.weeks?", p):
        return "quarterly"
    if re.search(r"nine.month|six.month|year.to.date|first half|second half", p):
        return "year_to_date_or_half_year"
    if re.search(r"\b20\d\d\b|\bfy\s*\d+", p):
        return "annual_or_date"
    return "unspecified"


def run():
    m = manifest()
    flags, totals = [], Counter()
    for a, f in m["filings"].items():
        rec = read_json(ROOT / "data" / "extracted_filings" / f"{a}.json")
        text = (ROOT / m["documents"][a]["path"]).read_text(encoding="utf-8")
        for field, i, why in old.check_content(rec, text):
            flags.append(dict(accession=a, ticker=f["ticker"], field=field, item=i, check="existing_content_check", detail=why))
        for why in old.check_shape(rec):
            flags.append(dict(accession=a, ticker=f["ticker"], field="", item=0, check="shape", detail=why))

        for field, i, x in old.facts(rec):
            totals["facts"] += 1
            totals["type:" + x["extraction_type"]] += 1
            pt = period_type(x["period"])
            totals["period:" + pt] += 1

            def flag(check, detail):
                flags.append(dict(accession=a, ticker=f["ticker"], filing_date=f["filing_date"],
                                  field=field, item=i, check=check, detail=detail,
                                  source_text=x["source_text"]))

            if x["unit"] not in old.FIELDS[field]:
                flag("unit", f"Unit {x['unit']} is not allowed for {field}.")
            monetary = x["unit"] in old.CURRENCY_UNITS
            if monetary and not x["currency"]:
                flag("currency", "Monetary value has no currency.")
            if not monetary and x["currency"]:
                flag("currency", "Non-monetary value has a currency.")
            if field.endswith("_actual") and pt in ("long_term", "year_to_date_or_half_year", "annual_or_date"):
                flag("actual_period", f"Actual result has period {x['period']!r}.")
            if pt == "long_term":
                flag("long_term_target", f"Long-term target stored in {field}: {x['period']}.")
            if field.endswith("_actual") and re.search(r"(?i)\b(guidance|outlook)\b", x["source_text"]):
                flag("actual_guidance_wording", "Actual-result quotation also mentions guidance or outlook.")
            if x["low"] is not None and x["high"] is not None and x["value"] is not None:
                if not x["low"] <= x["value"] <= x["high"]:
                    flag("range", "Value lies outside its range.")
            desc = x.get("description") or ""
            if x["extraction_type"] == "explicit" and re.search(r"(?i)\binferr?ed\b|\bcalculated\b|\bnot stated\b|\bdoes not state\b", desc):
                flag("provenance", desc)
            if field.endswith("_change") and x["comparison"] is None:
                flag("comparison_unspecified", desc or "Change has no comparison period.")
            if field == "contract_order_value" and re.search(r"(?i)combined|group of|aggregate|several|multiple|total", desc):
                flag("aggregated_orders", desc)

        # Recalculate margin facts where the quotation contains exactly two simple
        # printed margin percentages and the extracted change is year over year.
        for field in ("gross_margin_change", "operating_margin_change"):
            for i, x in enumerate(rec["facts"][field] or []):
                if x["extraction_type"] != "calculated":
                    continue
                match = re.fullmatch(
                    r"\s*(?:GAAP |non-GAAP )?(?:gross|operating) margin\s*\|\s*(-?\d+(?:\.\d+)?)%\s*\|\s*(-?\d+(?:\.\d+)?)%\s*",
                    x["source_text"], re.I)
                if match:
                    totals["recalculated_margin_changes"] += 1
                    expected = float(match.group(1)) - float(match.group(2))
                    if x["unit"] == "basis_points":
                        expected *= 100
                    if abs(expected - x["value"]) > 0.051:
                        flag("calculated_value", f"Extracted {x['value']}; quoted margins differ by {expected}.")

        for i, g in enumerate(rec.get("guidance_magnitude") or []):
            totals["guidance_change_records"] += 1
            if re.search(r"~|approximately|>|<|more than|at least", g["source_text"], re.I):
                flags.append(dict(accession=a, ticker=f["ticker"], filing_date=f["filing_date"],
                                  field="guidance_magnitude", item=i, check="qualified_guidance_change",
                                  detail="Quotation contains an approximation or inequality; inspect whether numeric fields preserve it.",
                                  source_text=g["source_text"]))
    return {"totals": dict(totals), "flags": flags,
            "flag_counts": dict(Counter(x["check"] for x in flags))}


if __name__ == "__main__":
    result = run()
    write_new(DATA / "numerical_consistency.json", result)
    import json
    print(json.dumps(result, indent=2, ensure_ascii=False))
