"""Build machine-readable data-quality audit outputs from saved evidence.

Run from event-research:
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -W ignore -m reports.data_quality_build

Initial creation also requires --initial-sec and --initial-reviews. Later runs reuse
the evidence saved in reports/data_quality_audit/. Existing project data are read only.
"""
import sys

sys.dont_write_bytecode = True

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from extraction import extraction_schema as schema
from reports import data_quality_extraction_audit as extraction
from reports import data_quality_timestamp_audit as timestamps

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "data_quality_audit"

# Company announcements of the planned release time. These establish a planned window,
# not an exact dissemination timestamp.
CW_SCHEDULES = {
    "0000026324-24-000046": "https://curtisswright.com/news/press-releases/news-release-details/2024/Curtiss-Wright-to-Announce-Third-Quarter-2024-Financial-Results",
    "0001628280-26-007480": "https://curtisswright.com/news/press-releases/news-release-details/2026/Curtiss-Wright-To-Announce-Fourth-Quarter-And-Full-year-2025-Financial-Results",
    "0001628280-26-031693": "https://www.financialcontent.com/article/publisher/Curtiss-Wright%20Corporation",
    "0001628280-26-053847": "https://curtisswright.com/news/press-releases/news-release-details/2026/Curtiss-Wright-to-Announce-Second-Quarter-2026-Financial-Results",
}


def clean(x):
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.bool_,)):
        return bool(x)
    if isinstance(x, (float, np.floating)):
        return None if not np.isfinite(x) else float(x)
    if x is pd.NaT or x is pd.NA:
        return None
    return x


def dump(name, value):
    (OUT / name).write_text(json.dumps(clean(value), indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")


def save(name, frame):
    frame.to_csv(OUT / name, index=False)


def counts(s):
    return {str(k): int(v) for k, v in s.fillna("(unavailable)").value_counts(dropna=False).items()}


def ratio(a, b):
    return float(a / b) if b else None


def wilson(k, n):
    if not n:
        return [None, None]
    z = 1.959963984540054
    p = k / n
    den = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [float(mid - half), float(mid + half)]


def sensitivity(ts):
    base = ROOT / "reports" / "controlled_model_comparison"
    pred = pd.read_csv(base / "predictions.csv")
    trades = pd.read_csv(base / "trades.csv")
    groups = {
        "all_specific_concerns": set(ts.loc[ts.specific_timing_concern.fillna("") != "", "event_id"]),
        "earlier_CW_announcements": set(ts.loc[(ts.ticker == "CW") & (ts.specific_timing_concern.fillna("") != ""), "event_id"]),
        "later_CDNS_amendments": set(ts.loc[ts.linked_filings_after_decision.fillna("") != "", "event_id"]),
    }
    rows = []
    models = ["ridge_A", "ridge_B", "ridge_C", "ridge_D", "original_ridge", "original_bayes", "original_ml", "method_a"]
    for group, ids in groups.items():
        for model in models:
            p = pred[pred.model == model]
            q = p[~p.event_id.isin(ids)]

            def auc(d):
                y = (d.y_abn_5 > 0).astype(int)
                return roc_auc_score(y, d.forecast) if y.nunique() == 2 else np.nan

            t = trades[(trades.model == model) & (trades.variant == "existing_rule")]
            affected = t[t.event_id.isin(ids)]
            rows.append({
                "group": group, "model": model,
                "evaluated_events": len(p), "affected_evaluated_events": int(p.event_id.isin(ids).sum()),
                "auc_all": auc(p), "auc_excluding_affected": auc(q),
                "auc_change": auc(q) - auc(p),
                "trades": len(t), "affected_trades": len(affected),
                "pnl_all_usd": t.pnl.sum() if len(t) else np.nan,
                "affected_pnl_usd": affected.pnl.sum() if len(t) else np.nan,
                "absolute_affected_pnl_usd": affected.pnl.abs().sum() if len(t) else np.nan,
            })
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--initial-sec")
    ap.add_argument("--initial-reviews", nargs="+")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)

    sec_path = OUT / "sec_metadata_snapshot.json"
    review_path = OUT / "extraction_source_review.json"
    if args.initial_sec:
        if sec_path.exists():
            raise FileExistsError(sec_path)
        dump(sec_path.name, timestamps.compact_sec(json.loads(Path(args.initial_sec).read_text())))
    if args.initial_reviews:
        if review_path.exists():
            raise FileExistsError(review_path)
        review = {
            "reviewer": "AI-assisted source review performed for this audit; not human-adjudicated",
            "filings": [], "completeness": [],
        }
        for p in args.initial_reviews:
            d = json.loads(Path(p).read_text())
            review["filings"].extend(d["filings"])
            review["completeness"].extend(d["completeness"])
        dump(review_path.name, review)

    snapshot = json.loads(sec_path.read_text())
    review = json.loads(review_path.read_text())
    numeric, filings, issues, complete, manual = extraction.run(review)
    ts, ledger, calendar = timestamps.run(snapshot)

    ts["earlier_release_schedule_evidence"] = ts.accession.map(CW_SCHEDULES)
    ts["decision_precedes_recorded_availability"] = (
        pd.to_datetime(ts.assumed_decision_at, utc=True) <= pd.to_datetime(ts.recorded_available_at, utc=True))
    ts["decision_before_public_availability_status"] = np.where(
        ts.decision_precedes_acceptance, "confirmed",
        "not indicated by SEC metadata; exact dissemination time unavailable")
    ts["next_session_entry_at"] = [
        timestamps.iso(timestamps.local(d, 9, 30)) for d in ts.next_session_entry_day]

    # Compare the original saved panels as well as the controlled-comparison panel.
    original_checks = {}
    by_id = ts.set_index("event_id")
    for name in ["method_a_panel", "earnings_study"]:
        d = pd.read_csv(ROOT / "out" / f"{name}.csv")
        d = d[d.event_id.isin(by_id.index)]
        a = by_id.loc[d.event_id]
        entry = pd.to_datetime(d.entry).dt.strftime("%Y-%m-%d").to_numpy()
        check = {
            "rows": len(d),
            "entry_equals_open_after_reaction_day": int((entry == a.next_session_entry_day.to_numpy()).sum()),
            "entry_equals_first_open_after_filing": int((entry == a.recorded_first_open_after_filing.to_numpy()).sum()),
        }
        if "reaction_day" in d:
            check["reaction_day_mismatches"] = int(
                (pd.to_datetime(d.reaction_day).dt.strftime("%Y-%m-%d").to_numpy() != a.assigned_reaction_day.to_numpy()).sum())
        original_checks[name] = check

    magnitudes = []
    for f in filings.itertuples():
        rec = json.loads((ROOT / "data" / "extracted_filings" / f"{f.accession}.json").read_text())
        text = schema.squash((ROOT / "data" / "raw_filings" / f"{f.accession}.txt").read_text())
        for i, m in enumerate(rec.get("guidance_magnitude") or []):
            own = issues[(issues.accession == f.accession) & (issues.field == "guidance_magnitude") & (issues.item == i)]
            magnitudes.append({
                "accession": f.accession, "ticker": f.ticker, "filing_date": f.filing_date, "item": i, **m,
                "normalized_quote_match": schema.quoted(m["source_text"], text),
                "review_issues": " | ".join(own.explanation.tolist()),
            })
    magnitudes = pd.DataFrame(magnitudes)

    # Confidence is evaluated at filing level. Missing qualitative content is reported separately.
    filings["numeric_errors"] = [
        int(((issues.accession == a) & (issues.severity == "error")).sum()) for a in filings.accession]
    filings["numeric_minor_or_uncertain"] = [
        int(((issues.accession == a) & issues.severity.isin(["minor", "uncertain"])).sum()) for a in filings.accession]
    filings["llm_issue_under_prompt"] = (
        (filings.numeric_errors > 0)
        | (filings.guidance_prompt_verdict == "incorrect")
        | (filings.event_type_verdict == "incorrect")
        | (filings.novelty_verdict == "incorrect"))
    filings["llm_issue_against_reference"] = (
        filings.llm_issue_under_prompt | (filings.guidance_reference_verdict == "incorrect"))

    confidence = []
    for level, g in filings.groupby("extraction_confidence"):
        n = numeric[numeric.accession.isin(g.accession)]
        c = complete[complete.accession.isin(g.accession)]
        confidence.append({
            "confidence": level, "filings": len(g), "numeric_facts": len(n),
            "numeric_errors": int((n.review_verdict == "error").sum()),
            "numeric_minor_issues": int((n.review_verdict == "minor_issue").sum()),
            "numeric_uncertain": int((n.review_verdict == "uncertain").sum()),
            "guidance_correct_under_prompt": int((g.guidance_prompt_verdict == "correct").sum()),
            "guidance_incorrect_under_prompt": int((g.guidance_prompt_verdict == "incorrect").sum()),
            "guidance_incorrect_against_reference": int((g.guidance_reference_verdict == "incorrect").sum()),
            "filings_with_llm_issue_under_prompt": int(g.llm_issue_under_prompt.sum()),
            "filings_with_llm_issue_against_reference": int(g.llm_issue_against_reference.sum()),
            "full_review_facts": len(c),
            "full_review_captured": int((c.status == "captured").sum()),
        })
    confidence = pd.DataFrame(confidence)

    metric_rows = []

    def add(scope, measure, numerator, denominator, definition):
        lo, hi = wilson(numerator, denominator)
        metric_rows.append({
            "scope": scope, "measure": measure, "numerator": int(numerator), "denominator": int(denominator),
            "value": ratio(numerator, denominator), "wilson_95_low": lo, "wilson_95_high": hi,
            "definition": definition,
        })

    add("40 filings", "normalized quotation match", numeric.normalized_quote_match.sum(), len(numeric),
        "Numerical facts whose quotation is found after normalizing case, spacing and punctuation.")
    add("40 filings", "literal quotation match", numeric.literal_quote_match.fillna(False).astype(bool).sum(), len(numeric),
        "Numerical facts whose quotation pieces occur literally; ellipsis-separated pieces are checked individually.")
    x = numeric[numeric.xbrl_check != ""]
    add("40 filings", "SEC XBRL agreement", (x.xbrl_check == "match").sum(), len(x),
        "Agreement among numerical facts with comparable SEC data.")
    add("40 filings", "numerical precision", (numeric.review_verdict != "error").sum(), len(numeric),
        "Share without a material numerical error. Minor and uncertain cases remain in the numerator.")
    add("40 filings", "strict numerical precision", (numeric.review_verdict == "no_error_found").sum(), len(numeric),
        "Share with no material, minor or uncertain issue recorded.")
    add("40 filings", "guidance accuracy under original prompt",
        (filings.guidance_prompt_verdict == "correct").sum(), len(filings),
        "Filings whose guidance label follows the original single-filing prompt.")
    add("40 filings", "guidance agreement with historical reference",
        (filings.guidance_reference_verdict == "correct").sum(), len(filings),
        "Filings whose guidance label matches the historical comparison requested for this audit.")

    five = set(complete.accession)
    n5 = numeric[numeric.accession.isin(five)]
    add("5 complete filings", "numerical precision", (n5.review_verdict != "error").sum(), len(n5),
        "Extracted numerical facts without a material error.")
    for scope, c in [("5 complete filings", complete)] + [
            (f"{t} {d}", g) for (t, d), g in complete.groupby(["ticker", "filing_date"], sort=False)]:
        ins = c[c.in_schema.astype(bool)]
        add(scope, "recall within extraction schema", (ins.status == "captured").sum(), len(ins),
            "Fully captured reference facts divided by reference facts covered by the extraction schema.")
        add(scope, "recall of all material facts", (c.status == "captured").sum(), len(c),
            "Fully captured reference facts divided by all material facts identified in the requested topics.")
        add(scope, "partial-credit recall of all material facts",
            (c.status == "captured").sum() + 0.5 * (c.status == "partial").sum(), len(c),
            "Captured facts count as one and partial facts as one half.")
    # Partial credit can be fractional; restore exact numerators below.
    metrics = pd.DataFrame(metric_rows)
    metrics["numerator"] = metrics["numerator"].astype(float)
    scopes = {"5 complete filings": complete}
    scopes.update({f"{t} {d}": g for (t, d), g in complete.groupby(["ticker", "filing_date"], sort=False)})
    for i, r in metrics.iterrows():
        if r.measure.startswith("partial-credit"):
            c = scopes[r.scope]
            v = float((c.status == "captured").sum() + 0.5 * (c.status == "partial").sum())
            metrics.at[i, "numerator"] = v
            metrics.at[i, "value"] = ratio(v, len(c))
            metrics.loc[i, ["wilson_95_low", "wilson_95_high"]] = np.nan

    classes = []
    mapping = {"maintained": "reaffirmed"}
    extracted = filings.llm_guidance.replace(mapping)
    for label in ["raised", "lowered", "reaffirmed", "withdrawn", "newly_issued", "mixed", "unclear", "not_disclosed"]:
        pred = extracted == label
        truth = filings.reference_guidance == label
        tp = int((pred & truth).sum())
        classes.append({
            "guidance_class": label, "extracted": int(pred.sum()), "reference": int(truth.sum()),
            "true_positive": tp, "precision": ratio(tp, int(pred.sum())), "recall": ratio(tp, int(truth.sum())),
        })
    classes = pd.DataFrame(classes)

    unresolved = []
    for r in ts.itertuples():
        specific = r.specific_timing_concern or ""
        unresolved.append({
            "area": "timestamp", "accession": r.accession, "ticker": r.ticker, "filing_date": r.filing_date,
            "priority": "high" if specific else "low",
            "issue": specific if specific else "Exact public dissemination timestamp unavailable",
            "detail": (
                f"SEC accepted {r.acceptance_exchange_local}; assumed decision {r.assumed_decision_at}. "
                f"Exact publication time is unavailable. Flags: {r.flags or 'none'}."),
            "in_panel": r.in_panel, "evaluated": r.evaluated,
        })
    for r in issues.itertuples():
        if r.severity in ("error", "uncertain"):
            unresolved.append({
                "area": "numerical extraction", "accession": r.accession, "ticker": r.ticker,
                "filing_date": r.filing_date, "priority": "high" if r.severity == "error" else "medium",
                "issue": f"{r.field}[{r.item}]: {r.dimension}", "detail": r.explanation,
            })
    for r in filings.itertuples():
        for name, verdict, detail in [
            ("guidance", r.guidance_reference_verdict, r.guidance_explanation),
            ("novelty", r.novelty_verdict, r.novelty_explanation),
            ("event type", r.event_type_verdict, r.event_type_explanation),
            ("deterministic tone", r.tone_verdict, r.tone_explanation),
        ]:
            if verdict != "correct":
                unresolved.append({
                    "area": name, "accession": r.accession, "ticker": r.ticker, "filing_date": r.filing_date,
                    "priority": "high" if verdict == "incorrect" else "medium",
                    "issue": f"{name}: {verdict}", "detail": detail,
                })
    unresolved = pd.DataFrame(unresolved)

    recommendations = pd.DataFrame([
        (1, "before controlled comparison", "Complete independent human adjudication",
         "Have two reviewers label a stratified sample, including all disagreements and both lower-confidence filings. Keep the existing manual audit sheet intact until its owner chooses to edit it.",
         "The existing audit sheet contains no completed verdicts; this audit is AI-assisted."),
        (2, "before controlled comparison", "Version a separate corrected extraction dataset",
         "Review NOC 2026-01-27, SMCI 2026-05-05 and META 2025-07-30. Add newly_issued and store guidance changes separately for each metric and fiscal period.",
         "A single filing-level label hides new forecasts and changes that are visible only against earlier guidance."),
        (3, "before controlled comparison", "Compare guidance with earlier same-period guidance",
         "Build comparisons only from documents available before the decision. Preserve explicit, calculated, inferred and unavailable labels, and store approximation and inequality qualifiers.",
         "The current prompt sees one filing and often returns unclear."),
        (4, "before controlled comparison", "Exclude LLM novelty and confidence as predictive features",
         "Retain confidence only as a possible review flag. Define novelty separately for each fact against earlier public information, and validate it before use.",
         "LLM novelty is constant and confidence is nearly constant."),
        (5, "before controlled comparison", "Expand and validate qualitative fields",
         "Add demand, operational constraints, material risks, segment results and margin guidance. Use multi-label event types. Replace keyword tone or validate it against human labels.",
         "The current schema omits many material facts, and deterministic tone misclassifies several releases."),
        (6, "before controlled comparison", "Enforce point-in-time event construction",
         "Keep later CDNS amendments in a separate dated history. Build event identity and all features only from filings available at the decision.",
         "Two CDNS events link to amendments accepted after the decision."),
        (7, "before controlled comparison", "Record company announcement and SEC dissemination times separately",
         "Collect timestamped issuer or newswire records for the eight retained CW events and a sample of other events. Keep unknown exact times null and label them uncertain.",
         "All 386 historical availability times are assumed."),
        (8, "before controlled comparison", "Use one prediction target and preserve missingness",
         "Train and evaluate on the same target, preferably y_abn_5 for this comparison. Add missingness indicators and use stronger regularization for sparse filing features.",
         "Original strategies train on raw returns; 43.4% of evaluated fundamental feature cells are missing."),
        (9, "before controlled comparison", "Extract and validate the full modeling sample",
         "If LLM features will be tested, run the frozen extraction process on every training and evaluation event, then audit a random subset outside the original 40.",
         "Only 40 filings have LLM extractions, and the existing controlled comparison used deterministic filing features."),
        (10, "before controlled comparison", "Freeze a new configuration and reserve future data",
         "Create a separate rerun with corrected inputs, including exclusion sensitivity for flagged events. Evaluate on future or otherwise untouched events.",
         "The same 278 evaluated events have already been examined repeatedly."),
        (11, "before adding foreign listings", "Assign calendars by the traded security",
         "Map each security to its listing exchange, time zone and historical holiday calendar. Support 6-K filings if foreign issuers are added.",
         "Current events all use US listings; TSM, ASML and ARM have no events in this dataset."),
        (12, "ongoing", "Record live publication observations prospectively",
         "Store SEC acceptance, observed dissemination and pipeline first-seen times as separate fields. Do not backfill historical availability from a later pipeline observation.",
         "The first-seen ledger contains only seven observations from December 2026."),
    ], columns=["priority", "when", "recommendation", "action", "reason"])
    recommendations["status"] = "recommended; not applied"

    sens = sensitivity(ts)
    save("extraction_numeric_audit.csv", numeric)
    save("extraction_guidance_magnitudes.csv", magnitudes)
    save("extraction_filing_audit.csv", filings)
    save("extraction_numeric_issues.csv", issues)
    save("extraction_completeness_audit.csv", complete)
    save("extraction_metrics.csv", metrics)
    save("extraction_guidance_classes.csv", classes)
    save("extraction_confidence.csv", confidence)
    save("timestamp_audit.csv", ts)
    save("first_seen_comparison.csv", ledger)
    save("timestamp_sensitivity.csv", sens)
    save("unresolved_events.csv", unresolved)
    save("recommended_corrections.csv", recommendations)

    flags = ts["flags"].fillna("").str.split(";").explode()
    specific = ts[ts.specific_timing_concern.fillna("") != ""]
    summary = {
        "manual_audit": manual,
        "sec_metadata_retrieved_at_utc": snapshot["retrieved_at_utc"],
        "extraction": {
            "filings": len(filings), "numeric_facts": len(numeric), "guidance_magnitudes": len(magnitudes),
            "source_hashes_match": int(filings.source_text_hash_matches.sum()),
            "automated_numeric_problems": int((numeric.automated_problems != "").sum()),
            "review_numeric_checked": int(filings.numeric_checked.sum()),
            "numeric_verdicts": counts(numeric.review_verdict),
            "extraction_types": counts(numeric.extraction_type),
            "actual_or_guidance": counts(numeric.actual_or_guidance),
            "units": counts(numeric.unit), "currencies": counts(numeric.currency),
            "guidance_llm": counts(filings.llm_guidance),
            "guidance_reference": counts(filings.reference_guidance),
            "guidance_evidence_types": counts(filings.guidance_evidence_type),
            "guidance_prompt_verdicts": counts(filings.guidance_prompt_verdict),
            "guidance_reference_verdicts": counts(filings.guidance_reference_verdict),
            "novelty": counts(filings.novelty_verdict),
            "event_type": counts(filings.event_type_verdict),
            "tone": counts(filings.tone_verdict),
            "deterministic_disagreements": int(filings.deterministic_disagreement.sum()),
            "completeness_status": counts(complete.status),
            "review_guidance_quotes_not_found": filings.loc[
                filings.guidance_quote_found == False, ["ticker", "filing_date", "guidance_quote"]].to_dict("records"),
            "review_completeness_quotes_not_found": complete.loc[
                ~complete.quote_found, ["ticker", "filing_date", "quote"]].to_dict("records"),
        },
        "timestamps": {
            "events": len(ts), "unique_accessions": int(ts.accession.nunique()),
            "in_panel": int(ts.in_panel.sum()), "evaluated": int(ts.evaluated.sum()),
            "status": counts(ts.timing_status), "sessions": counts(ts.session_at_acceptance),
            "flags": counts(flags[flags != ""]),
            "events_with_errors": int((ts.errors != "").sum()),
            "specific_concerns": len(specific),
            "specific_concerns_in_panel": int(specific.in_panel.sum()),
            "specific_concerns_evaluated": int(specific.evaluated.sum()),
            "decision_precedes_acceptance": int(ts.decision_precedes_acceptance.sum()),
            "decision_precedes_recorded_availability": int(ts.decision_precedes_recorded_availability.sum()),
            "minimum_hours_acceptance_to_decision": float(ts.hours_acceptance_to_decision.min()),
            "median_hours_acceptance_to_decision": float(ts.hours_acceptance_to_decision.median()),
            "calendar": calendar, "original_panels": original_checks,
            "first_seen_rows": len(ledger),
            "first_seen_overlap": int(ledger.in_386_event_dataset.sum()),
        },
    }
    dump("summary.json", summary)
    dump("extraction_audit.json", {
        "reviewer": review["reviewer"], "manual_audit": manual,
        "filings": json.loads(filings.to_json(orient="records")),
        "numeric_facts": json.loads(numeric.to_json(orient="records")),
        "guidance_magnitudes": json.loads(magnitudes.to_json(orient="records")),
        "completeness": json.loads(complete.to_json(orient="records")),
        "metrics": json.loads(metrics.to_json(orient="records")),
    })
    print(json.dumps(clean(summary), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
