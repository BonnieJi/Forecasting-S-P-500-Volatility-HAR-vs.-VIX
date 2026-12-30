"""Compare original and proposed extraction outputs."""
import sys

sys.dont_write_bytecode = True

import csv
import json
from collections import Counter

from extraction_v2 import guidance, human_audit
from extraction_v2.sources import DATA, ROOT, manifest, read_json, write_new


def fmt(x):
    return f"{x:,.4f}".rstrip("0").rstrip(".")


def describe(s):
    if s["status"] == "unavailable":
        return "unavailable"
    if s["form"] == "range":
        v = f"{fmt(s['low'])} to {fmt(s['high'])}"
    elif s["form"] == "point":
        v = fmt(s["value"])
    elif s["form"] == "lower_bound":
        v = ("> " if s["qualifier"] == "strict_inequality" else ">= ") + fmt(s["low"])
    elif s["form"] == "upper_bound":
        v = ("< " if s["qualifier"] == "strict_inequality" else "<= ") + fmt(s["high"])
    elif s["form"] == "withdrawn":
        return "withdrawn"
    else:
        return s["statement"] or "qualitative"
    if s["qualifier"] == "approximate":
        v = "~" + v
    return " ".join(str(x) for x in (v, s["unit"], s["currency"]) if x)


def write_csv(path, rows, columns=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    columns = columns or list(rows[0])
    with path.open("x", encoding="utf-8-sig", newline="") as h:
        w = csv.DictWriter(h, fieldnames=columns)
        w.writeheader()
        w.writerows(rows)


def cell(x):
    return str(x).replace("|", "/").replace("\n", " ")


def run():
    m = manifest()
    _, audit = human_audit.read_csv(ROOT / "reports" / "data_quality_audit" / "extraction_filing_audit.csv")
    audit = {r["accession"]: r for r in audit}
    filings, items, qualitative, review = [], [], [], []
    work_columns, _ = human_audit.read_csv(human_audit.WORK)

    for a, f in m["filings"].items():
        new = read_json(DATA / "proposed" / f"{a}.json")
        old = read_json(ROOT / "data" / "extracted_filings" / f"{a}.json")
        gs = new["guidance"]
        counts = Counter(g["direction"] for g in gs)
        summary = guidance.summarize(gs)
        ref = audit[a]["reference_guidance"]
        old_dir = old["guidance_direction"]["value"]
        old_norm = "reaffirmed" if old_dir == "maintained" else old_dir
        filings.append({
            "ticker": f["ticker"], "filing_date": f["filing_date"], "accession": a,
            "old_guidance": old_dir, "previous_ai_audit_reference": ref,
            "proposed_filing_summary": summary,
            "proposed_guidance_items": len(gs),
            "proposed_direction_counts": "; ".join(f"{k}: {v}" for k, v in sorted(counts.items())),
            "previous_guidance_available": sum(g["previous"]["status"] == "available" for g in gs),
            "conflicts": sum(bool(g["conflicts"]) for g in gs),
            "old_matches_previous_audit": old_norm == ref,
            "proposed_matches_previous_audit": summary == ref,
            "old_numeric_facts": sum(len(v or []) for v in old["facts"].values()),
            "proposed_numeric_facts": sum(len(v or []) for v in new["numeric_facts"].values()),
            "proposed_qualitative_facts": "" if new["qualitative"] is None else len(new["qualitative"]),
            "human_validation": "pending",
        })

        def add_review(kind, i, value, period, quote, extraction_type, description, unit="", currency=""):
            d = m["documents"][a]
            r = {c: "" for c in work_columns}
            text = (ROOT / d["path"]).read_text(encoding="utf-8")
            r.update({
                "review_id": f"proposed-{kind}-{a}-{i}", "review_set": "proposed_" + kind,
                "priority": "1" if kind == "guidance" else "2" if a in human_audit.FULL else "4",
                "priority_reason": "Proposed guidance" if kind == "guidance" else "Proposed qualitative extraction",
                "ticker": f["ticker"], "filing_date": f["filing_date"], "accession": a,
                "field": kind, "item": str(i), "extracted": value, "period": period,
                "source_text": quote or "", "extraction_type": extraction_type or "",
                "description": description, "unit": unit or "", "currency": currency or "",
                "source_filing": d["path"], "text_file": d["path"], "sec_link": d["url"],
                "source_context": human_audit.context(text, quote),
                "previous_filings": ";".join(m["documents"][p]["path"] for p in reversed(f["previous"])),
                "actual_or_guidance": "guidance" if kind == "guidance" else "",
            })
            review.append(r)

        for i, g in enumerate(gs):
            c, p = g["current"], g["previous"]
            row = {
                "ticker": f["ticker"], "filing_date": f["filing_date"], "accession": a, "item": i,
                "metric": g["metric"], "scope": g["scope"], "basis": g["basis"],
                "fiscal_period": g["fiscal_period"], "period_type": g["period_type"],
                "current_guidance": describe(c),
                "current_low": c["low"], "current_high": c["high"], "current_value": c["value"],
                "current_midpoint_calculated": c["midpoint"]["value"],
                "current_unit": c["unit"], "current_currency": c["currency"],
                "current_extraction_type": c["extraction_type"],
                "previous_guidance": describe(p),
                "previous_low": p["low"], "previous_high": p["high"], "previous_value": p["value"],
                "previous_midpoint_calculated": p["midpoint"]["value"],
                "previous_unit": p["unit"], "previous_currency": p["currency"],
                "previous_extraction_type": p["extraction_type"],
                "direction": g["direction"], "comparison_type": g["comparison_type"],
                "midpoint_change_calculated": g["midpoint_change"]["value"],
                "range_change": g["range_change"],
                "current_source_accession": c["source_accession"], "current_source_text": c["source_text"],
                "previous_source_accession": p["source_accession"], "previous_source_text": p["source_text"],
                "stated_change": g["stated_change"]["direction"] if g["stated_change"] else "",
                "stated_change_source_text": g["stated_change"]["source_text"] if g["stated_change"] else "",
                "conflicts": "; ".join(g["conflicts"]), "notes": g["notes"] or "",
            }
            items.append(row)
            desc = (
                f"{g['metric']} ({g['scope']}, {g['basis'] or 'basis unspecified'}), {g['period_type']}. "
                f"Current: {describe(c)}. Previous: {describe(p)}. "
                f"Comparison: {g['comparison_type']}. "
                f"Previous source: {p['source_accession'] or 'unavailable'}. "
                f"Previous quotation: {p['source_text'] or 'unavailable'}. "
                f"Stated change: {row['stated_change_source_text'] or 'none'}. "
                f"Conflicts: {row['conflicts'] or 'none'}. Notes: {g['notes'] or ''}")
            add_review("guidance", i, f"{g['metric']}: {g['direction']}", g["fiscal_period"],
                       c["source_text"], c["extraction_type"], desc, c["unit"], c["currency"])
        if not gs:
            add_review("guidance", 0, "No guidance extracted", "", "", "",
                       "Read the full filing to confirm that it contains no guidance.")

        for i, q in enumerate(new["qualitative"] or []):
            qualitative.append({
                "ticker": f["ticker"], "filing_date": f["filing_date"], "accession": a, "item": i,
                "category": q["category"], "statement": q["statement"],
                "extraction_type": q["extraction_type"], "period": q["period"],
                "direction": q["direction"], "novelty": q["novelty"]["status"],
                "novelty_explanation": q["novelty"]["explanation"],
                "confidence": q["confidence"]["level"], "confidence_reason": q["confidence"]["reason"],
                "source_text": q["source_text"],
                "previous_accession": q["novelty"]["previous_accession"] or "",
                "previous_source_text": q["novelty"]["previous_source_text"] or "",
            })
            add_review("qualitative", i, f"{q['category']}: {q['statement']}", q["period"], q["source_text"],
                       q["extraction_type"],
                       f"Direction: {q['direction']}. Novelty: {q['novelty']['status']} — {q['novelty']['explanation']}. "
                       f"Previous source: {q['novelty']['previous_accession'] or 'none'}. "
                       f"Previous quotation: {q['novelty']['previous_source_text'] or 'none'}. "
                       f"Confidence: {q['confidence']['level']} — {q['confidence']['reason']}.")

    out = DATA / "comparison"
    write_csv(out / "filing_comparison.csv", filings)
    write_csv(out / "guidance_items.csv", items)
    write_csv(out / "qualitative_items.csv", qualitative)
    review.sort(key=lambda r: int(r["priority"]))
    write_csv(DATA / "human_audit" / "proposed_audit.csv", review, work_columns)

    stats = {
        "filings": len(filings),
        "guidance_items": len(items),
        "guidance_directions": dict(Counter(r["direction"] for r in items)),
        "comparison_types": dict(Counter(r["comparison_type"] for r in items)),
        "period_types": dict(Counter(r["period_type"] for r in items)),
        "previous_available": sum(r["previous_guidance"] != "unavailable" for r in items),
        "previous_from_earlier_filing": sum(bool(r["previous_source_accession"]) and r["previous_source_accession"] != r["accession"] for r in items),
        "previous_from_current_filing": sum(r["previous_source_accession"] == r["accession"] for r in items),
        "conflicts": sum(bool(r["conflicts"]) for r in items),
        "old_filing_directions": dict(Counter(r["old_guidance"] for r in filings)),
        "proposed_filing_summaries": dict(Counter(r["proposed_filing_summary"] for r in filings)),
        "old_matches_previous_audit": sum(r["old_matches_previous_audit"] for r in filings),
        "proposed_matches_previous_audit": sum(r["proposed_matches_previous_audit"] for r in filings),
        "qualitative_filings": sum(r["proposed_qualitative_facts"] != "" for r in filings),
        "qualitative_items": len(qualitative),
        "qualitative_by_filing": {f"{r['ticker']} {r['filing_date']}": r["proposed_qualitative_facts"]
                                  for r in filings if r["proposed_qualitative_facts"] != ""},
        "qualitative_categories": dict(Counter(r["category"] for r in qualitative)),
        "qualitative_novelty": dict(Counter(r["novelty"] for r in qualitative)),
        "qualitative_confidence": dict(Counter(r["confidence"] for r in qualitative)),
        "qualitative_types": dict(Counter(r["extraction_type"] for r in qualitative)),
    }
    write_new(out / "summary.json", stats)

    lines = [
        "# Comparison of original and proposed extraction",
        "",
        "Both versions were tested on the same 40 filings. The proposed results are provisional until a human reviewer checks them. This comparison measures extraction output only.",
        "",
        "The original extraction gives one guidance direction per filing. The proposed extraction gives one per metric and fiscal period. The proposed filing summary below is an auxiliary label used only for comparison; inspect the individual items in `extraction_v2/data/comparison/guidance_items.csv`.",
        "",
        "The reference column comes from the previous AI-assisted audit. That audit inferred newly issued guidance when no earlier forecast was found. The proposed rules use `unknown` when previous guidance is unavailable, unless the company explicitly announces an initiation. Agreement with that reference is therefore affected by this change in definition.",
        "",
        f"- Original filing labels matching the previous audit reference: {stats['old_matches_previous_audit']}/40.",
        f"- Proposed filing summaries matching the previous audit reference: {stats['proposed_matches_previous_audit']}/40.",
        f"- Proposed guidance items: {len(items)}; previous comparable guidance found for {stats['previous_available']}.",
        "",
        "| Filing | Original | Previous audit reference | Proposed summary | Proposed item directions |",
        "| --- | --- | --- | --- | --- |",
    ]
    for r in filings:
        lines.append("| " + " | ".join(cell(x) for x in (
            f"{r['ticker']} {r['filing_date']}", r["old_guidance"], r["previous_ai_audit_reference"],
            r["proposed_filing_summary"], r["proposed_direction_counts"] or "none")) + " |")
    lines += ["", "## Guidance items with a comparable previous value", "",
              "| Filing | Metric and period | Previous | Current | Proposed direction | Comparison |",
              "| --- | --- | --- | --- | --- | --- |"]
    for r in items:
        if r["previous_guidance"] != "unavailable":
            name = r["metric"] + ("" if r["scope"] == "company" else f" ({r['scope']})")
            if r["basis"]:
                name += f", {r['basis']}"
            lines.append("| " + " | ".join(cell(x) for x in (
                f"{r['ticker']} {r['filing_date']}", f"{name}; {r['fiscal_period']}",
                r["previous_guidance"], r["current_guidance"], r["direction"], r["comparison_type"])) + " |")
    lines += ["", "## Qualitative extraction", "",
              "The original schema had no dedicated fields for the ten qualitative categories. The proposed qualitative extraction was run on the five filings previously reviewed in full.", "",
              "| Filing | Proposed qualitative facts |", "| --- | ---: |"]
    for k, v in stats["qualitative_by_filing"].items():
        lines.append(f"| {k} | {v} |")
    lines += ["", "| Category | Facts |", "| --- | ---: |"]
    from extraction_v2.schema import QUAL_CATEGORIES
    for k in QUAL_CATEGORIES:
        lines.append(f"| {k} | {stats['qualitative_categories'].get(k, 0)} |")
    lines += ["", "Numerical facts are copied unchanged from the original extraction. The number of qualitative facts is a coverage count; it does not establish precision or recall.", ""]
    write_new(ROOT / "extraction_v2" / "comparison.md", "\n".join(lines))
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    run()
