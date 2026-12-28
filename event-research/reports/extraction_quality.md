# LLM extraction quality

Model: Claude Opus 5.6 (Cursor subagents, inherited from the parent chat). Run by: 8 separate Cursor agents, 5 filings each, prompt and filing text only, no API key.

40 of 40 filings extracted, 20 companies, 6 filing quarters.

## Machine checks

- Extracted numbers: 459
- Numbers with a quote or format problem: 0
- Numbers comparable with SEC XBRL data: 129, of which 129 match

These checks cannot see missed facts or a real number filed under the wrong field.

| Field | Filings with a value | Numbers | Problems | SEC match | SEC differs |
| --- | --- | --- | --- | --- | --- |
| revenue_actual | 39 | 39 | 0 | 38 | 0 |
| revenue_guidance | 30 | 40 | 0 | 0 | 0 |
| eps_actual | 38 | 64 | 0 | 34 | 0 |
| eps_guidance | 18 | 33 | 0 | 0 | 0 |
| gross_margin_actual | 28 | 45 | 0 | 20 | 0 |
| gross_margin_change | 26 | 64 | 0 | 0 | 0 |
| operating_margin_actual | 37 | 63 | 0 | 37 | 0 |
| operating_margin_change | 32 | 72 | 0 | 0 | 0 |
| contract_order_value | 5 | 15 | 0 | 0 | 0 |
| backlog | 11 | 13 | 0 | 0 | 0 |
| backlog_change | 10 | 11 | 0 | 0 | 0 |

### To check first

None.

## Human audit

Not started. Fill in the `verdict` column of `data/audited_filings/audit_sheet.csv`.
