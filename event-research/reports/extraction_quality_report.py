"""Write reports/extraction_quality.md from the machine checks and the human audit.

python -m reports.extraction_quality_report
"""
import json
from pathlib import Path

from extraction import extraction_schema as schema
from extraction.filing_extractor import DONE, sample
from validation import extraction_metrics as metrics

OUT = Path(__file__).with_name("extraction_quality.md")


def pct(x):
    return "n/a" if x is None or x != x else f"{100 * x:.0f}%"


def table(head, rows):
    return ["| " + " | ".join(head) + " |", "|" + " --- |" * len(head)] + \
           ["| " + " | ".join(str(c).replace("|", "/") for c in r) + " |" for r in rows] + [""]


def main():
    rows, broken = metrics.machine()
    filings = sample()
    run = json.loads((DONE / "_run.json").read_text()) if (DONE / "_run.json").exists() else {}
    numbers = rows[rows.field.isin(schema.FIELDS)]
    compared = numbers[numbers.sec_check != ""]
    lines = [
        "# LLM extraction quality", "",
        f"Model: {run.get('model', 'not recorded')}. Run by: {run.get('how', 'not recorded')}.", "",
        f"{len(filings) - len(broken)} of {len(filings)} filings extracted, {filings.ticker.nunique()} companies, "
        f"{filings.filing_quarter.nunique()} filing quarters.", "",
        "## Machine checks", "",
        f"- Extracted numbers: {len(numbers)}",
        f"- Numbers with a quote or format problem: {(numbers.problem != '').sum()}",
        f"- Numbers comparable with SEC XBRL data: {len(compared)}, of which {(compared.sec_check == 'match').sum()} match", "",
        "These checks cannot see missed facts or a real number filed under the wrong field.", "",
    ]
    lines += table(["Field", "Filings with a value", "Numbers", "Problems", "SEC match", "SEC differs"], [
        [f, part.accession.nunique(), len(part), (part.problem != "").sum(),
         (part.sec_check == "match").sum(), (part.sec_check == "differs").sum()]
        for f in schema.FIELDS for part in [numbers[numbers.field == f]]])
    flagged = rows[(rows.problem != "") | (rows.sec_check == "differs")]
    lines += ["### To check first", ""]
    lines += table(["Ticker", "Accession", "Field", "Item", "Problem", "SEC value"], [
        [r.ticker, r.accession, r.field, r.item, r.problem or "differs from SEC data",
         "" if r.sec_value is None or r.sec_value != r.sec_value else f"{r.sec_value:.4g}"]
        for r in flagged.itertuples()]) if len(flagged) else ["None.", ""]
    lines += [f"- Not extracted: {b['ticker']} {b['accession']}: {b['problem']}" for b in broken]
    lines += ["## Human audit", ""]
    audit = metrics.human()
    if audit is None:
        lines += ["Not started. Fill in the `verdict` column of `data/audited_filings/audit_sheet.csv`.", ""]
    else:
        lines += [f"{audit['rows_done']} of {audit['rows_total']} rows checked.", ""]
        lines += table(["Field", "Checked", "Right", "Wrong", "Missed", "Precision", "Recall"], [
            [r.field, r.checked, r.right, r.wrong, r.missed, pct(r.precision), pct(r.recall)]
            for r in audit["by_field"].itertuples()])
        if len(audit["errors"]):
            lines += ["### Errors found", ""]
            lines += table(["Ticker", "Date", "Field", "Extracted", "Verdict", "Correct value", "Comment"], [
                [r.ticker, r.filing_date, r.field, r.extracted, r.verdict, r.correct_value, r.comment]
                for r in audit["errors"].itertuples()])
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
