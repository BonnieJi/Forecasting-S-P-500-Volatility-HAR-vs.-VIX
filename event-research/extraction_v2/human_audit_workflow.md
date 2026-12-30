# Human audit workflow

Run all commands from `event-research/`.

## Files

- Original audit sheet: `data/audited_filings/audit_sheet.csv`, 852 rows. It remains unchanged.
- Working copy: `extraction_v2/data/human_audit/working_audit.csv`, 1,044 rows. It contains all 852 original rows, five complete-filing checklists and the 187 candidate facts from the earlier completeness review.
- Proposed extraction review: `extraction_v2/data/human_audit/proposed_audit.csv`, 575 rows covering 501 guidance items, five filings with no proposed guidance, and 69 qualitative facts.

All verdicts, corrections and reviewer notes in both new working files start blank.

## Start reviewing

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m extraction_v2.human_audit serve
```

Open http://127.0.0.1:8765/ and enter your name. The server listens only on the local computer.

Each record shows the field, extracted value, unit, currency, period, accounting basis, actual-or-guidance label, supporting quotation and surrounding context. Colored labels and a filter distinguish explicit, calculated and inferred facts. You can read the saved current filing, switch to an earlier filing, or open the SEC filing.

## Review order

1. **Priority 1: 40 guidance-direction decisions.** One for each of the 40 filings.
2. **Priority 2: 278 records for five complete filings.** Boeing 2024-10-11, Alphabet 2026-02-04, L3Harris 2024-10-24, Marvell 2025-05-06 and Supermicro 2026-05-05. The guidance-direction decisions for these five filings are already in priority 1.
3. **Priority 3: 726 remaining records.** Review the nine minor numerical issues and two uncertain cases listed in `report.md` early in this group.
4. **Proposed extraction.** Start the server with the separate proposed file:

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m extraction_v2.human_audit serve --file extraction_v2/data/human_audit/proposed_audit.csv
```

Finish the original guidance review before opening the proposed results, so the proposed labels do not influence the first judgment.

## Verdicts

| Verdict | Use when |
| --- | --- |
| Correct | The value, unit, period, meaning and supporting evidence are all correct. |
| Incorrect value | The number, sign or range is wrong. |
| Incorrect unit | The unit, scale or currency is wrong. |
| Incorrect period | The fiscal period or comparison period is wrong. |
| Incorrect interpretation | The source is misread, including actual versus guidance, explicit versus inferred, or guidance direction. |
| Unsupported | The cited source does not support the extracted fact. |
| Missed fact | The filing contains a material fact that the extraction omitted. |
| Uncertain | The available evidence does not settle the question. Explain why. |

If several errors apply, choose the main one and describe the others in reviewer notes. Enter the corrected value when you can determine it. Saving requires a reviewer name and records the reviewer and UTC time. Every save is appended to a `.history.jsonl` file beside the working CSV.

## Complete-filing review

For each of the five filings, read the entire 8-K and its exhibits. Check financial results, guidance, demand, orders, backlog, pricing, operations, supply chain, capacity, management outlook, risks and changes in business conditions.

Use **Add missed fact** to create a separate record for each omitted material fact. The 187 completeness candidates came from an earlier AI review. For each candidate, mark it **correct** if the original extraction captured it, **missed fact** if the original extraction omitted it, or **uncertain** if its materiality or coverage is unclear. Use **unsupported** if the candidate itself is not supported by the filing.

On the complete-filing checklist, choose **correct** only if the original extraction missed no material fact. Otherwise choose **missed fact**.

## Spreadsheet alternative

You may edit the working CSV directly. Stop the review server first, and edit only `verdict`, `correct_value`, `comment`, `reviewer` and `reviewed_at_utc`. Use the verdict codes `correct`, `incorrect_value`, `incorrect_unit`, `incorrect_period`, `incorrect_interpretation`, `unsupported`, `missed_fact` and `uncertain`. Direct spreadsheet edits are not recorded in the history file.

## Progress and validation

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m extraction_v2.human_audit status
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m extraction_v2.human_audit validate
```

Add `--file extraction_v2/data/human_audit/proposed_audit.csv` to check the proposed extraction.

After review, group errors by field and verdict. Treat a numerical error as systematic when the same cause appears across multiple filings or companies. Record any resulting correction in a new version of the extraction, leaving historical results intact. Have a second reviewer adjudicate uncertain and disputed records where possible.
