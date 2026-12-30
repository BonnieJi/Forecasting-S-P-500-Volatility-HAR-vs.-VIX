# Revised extraction: design, test results and unresolved issues

The revised extraction separates guidance by metric and fiscal period, adds ten qualitative categories, and keeps three filing timestamps separate. It was tested on the existing 40 filings. All results are provisional until a human reviewer checks them. The same 40 filings were used to identify the original weaknesses, so this test is also dependent on the development sample.

All new work is in `extraction_v2/`. Original extractions, the original audit sheet and historical reports are unchanged. No backtest was run.

| Deliverable | File |
| --- | --- |
| Revised schema | `extraction_v2/revised_schema.json`, with validation in `extraction_v2/schema.py` |
| Guidance prompt | `extraction_v2/guidance_prompt.md` |
| Qualitative prompt | `extraction_v2/qualitative_prompt.md` |
| Human audit workflow | `extraction_v2/human_audit_workflow.md` |
| Old and proposed outputs | `extraction_v2/comparison.md` and `extraction_v2/data/comparison/` |
| Proposed extraction | `extraction_v2/data/proposed/` |
| Separate timestamps | `extraction_v2/timestamps.py` and `extraction_v2/data/timestamps.csv` |

## Why the original guidance results differed

The two scores measured different tasks. Under the original prompt, 36 of 40 labels were correct, one was incorrect and three were uncertain. Against previous guidance, 21 of 40 agreed.

The original prompt supplied only the current filing. It required `unclear` when that filing did not establish whether guidance was raised, maintained or lowered, and it had no category for newly issued guidance. It also reduced every filing to one direction.

Of the 19 disagreements:

- **14 were schema or single-filing limitations.** Thirteen were forecasts that the previous audit classified as newly issued because no earlier forecast for the same period was found, mostly guidance for the next quarter. The remaining case, Supermicro on 2026-05-05, changed annual sales guidance relative to February without stating the change in the current filing.
- **5 were judged incorrect against historical guidance.** Northrop Grumman on 2026-01-27 was labeled maintained without comparable previous numerical guidance. HEICO continued its outlook in two filings, but both were labeled unclear. HII raised its 2030 revenue target relative to an earlier filing. Meta raised the lower ends of its expense and capital expenditure ranges while describing them as narrowed.

The previous audit's 14 newly issued labels were themselves inferred. Absence from the available releases does not prove that guidance was never given on an earnings call or elsewhere.

## Revised guidance rules

Each guidance item stores the metric, business scope, accounting basis, fiscal period and period type. Current and previous guidance each have their own low, high or point value, unit, currency, qualifier, source accession and quotation. The program calculates midpoints separately for bounded ranges.

Previous guidance must refer to the same metric, scope, accounting basis and fiscal period. Earlier filings are restricted to the same company and to SEC acceptance before the current filing.

- If previous comparable guidance is unavailable, direction is `unknown`. The exception is an explicit announcement that the company is initiating the guidance, which is `newly_issued`.
- `reaffirmed` requires an explicit statement of reaffirmation or continuation. Equal values without such a statement are `unclear`.
- `comparison_type` is `explicit` when the filing states the change and `calculated` when the program derives it from the values. It is `unavailable` when no comparison can be made.
- If the filing's statement conflicts with the numerical comparison, direction is `unclear` and the conflict is recorded.
- Direction describes numerical movement. Higher expense guidance is `raised`; this says nothing by itself about whether the change benefits the company.

## Test of revised guidance

The 40 filings produced 501 guidance items: 306 annual, 154 quarterly, 28 long-term, one half-year and 12 unspecified. Previous guidance was recorded for 272 items, 268 from earlier filings and four from the current filing.

| Direction | Items |
| --- | ---: |
| Unknown | 229 |
| Unclear | 97 |
| Raised | 70 |
| Lowered | 61 |
| Reaffirmed | 44 |
| Withdrawn | 0 |
| Newly issued | 0 |

Comparisons were calculated for 170 items and explicit for 64. The other 267 had no comparison.

An auxiliary filing-level summary matches the previous AI audit in 19 of 40 filings, compared with 21 of 40 for the original extraction. This count is a poor measure of the revised extraction. The previous audit treated first observed forecasts as newly issued, while the revised rules use `unknown`. The auxiliary summary also gives every metric equal weight. Use the individual guidance items.

Issues found in the revised output:

1. **Five quotations do not contain the recorded value.** L3Harris 2024-04-25 has three such quotations, for Integrated Mission Systems revenue (current and previous) and Communication Systems revenue (current). Lockheed Martin 2025-07-22 has two, for previous CAS pension cost and previous FAS pension expense or income. The values themselves appear in the corresponding source filings, but the cited passages quote other table rows. A sixth flag, Intel's "100 million AI PCs", is only a difference in how the count is written. These are listed in `extraction_v2/data/guidance_quote_checks.json`. The initial outputs were preserved as extracted. The validator checks that a quotation exists in the source; it does not require every numerical value to appear in that quotation.
2. **Explicit changes can become unknown.** Marvell 2026-05-27 said it was significantly raising fiscal 2027 and 2028 revenue outlooks, and Oracle 2026-03-10 said it was raising fiscal 2027 revenue guidance to $90 billion. Their previous values were unavailable, so the final directions are `unknown`. Lockheed Martin 2025-07-22 similarly reaffirmed share repurchases without a previous value. Each company's statement remains in `stated_change`. A reviewer must decide whether an explicit statement should be sufficient for the final direction.
3. **Oracle's previous guidance was reconstructed.** For Oracle 2026-03-10, previous fiscal 2026 revenue and capital expenditure were derived from the current statement that both were unchanged. Both are marked inferred. A stricter reading would mark the previous values unavailable.
4. **Secondary metrics affect filing summaries.** Intel 2024-10-31 is mixed because annual capital spending, incentives and operating expenses moved in different directions. Lockheed Martin 2025-07-22 is mixed because pension-related and unallocated items increased while headline guidance decreased. The schema has no field identifying primary metrics.
5. **Operational plans were included as guidance.** Boeing 2024-10-11 produced three items about aircraft deliveries and production. These belong more naturally in the qualitative extraction.
6. **One conflict remains unresolved.** L3Harris 2024-04-25 described its revenue commitments as reaffirmed, while the lower end of revenue guidance rose from $20.7 billion to $20.8 billion. The result is `unclear`.
7. **Different guidance forms remain difficult to compare.** Supermicro 2026-05-05 changed fiscal 2026 sales guidance from at least $40.0 billion to $38.9–$40.4 billion. The revised result is `unclear`; the previous audit considered this a reduction.
8. **Repeated values are often unclear.** Of 97 unclear items, 71 have identical displayed current and previous guidance. This follows the requirement for explicit reaffirmation, but a human reviewer should check whether a broader company statement covered some of these items.
9. **Unit representation is limited.** Scaled units require a currency, so Marvell's share counts were converted from millions of shares into a full count. Metric names are free text, which can make matching across filings inconsistent.
10. **Withdrawals and explicit initiations are untested on real filings.** Neither occurred in this sample. Withdrawal is covered only by a unit test. A withdrawal whose previous guidance is unavailable would also be `unknown` under the current rules.

Northrop Grumman 2026-01-27, originally labeled maintained, is now `unknown` because the supplied earlier filings do not contain comparable numerical guidance.

## Numerical extraction

The existing numerical extraction is retained. All 459 numerical facts are copied unchanged into the proposed records. Change this approach only if the manual audit finds systematic errors.

The previous audit found nine minor issues and two uncertain cases among the 459 facts. Two additional minor issues occurred in separate guidance-change records.

| Filing | Issue | Assessment |
| --- | --- | --- |
| HII 2025-05-01 | Minor | The $15 billion revenue target for 2030 is stored as revenue guidance. Near-term guidance by business was omitted. |
| HII 2026-02-05 | Minor | The 2030 target of at least $16 billion is correctly a lower bound, but it is a long-term target stored as revenue guidance. |
| HII 2026-02-05 | Minor | A $147 million contract first disclosed on 2025-05-01 was repeated. Its full-year 2025 period is correct, but it could be counted twice. |
| Meta 2025-04-30 | Minor | Operating margin change is 3 percentage points from rounded margins of 41% and 38%. Unrounded figures give about 3.58 points. The description discloses this. |
| Northrop Grumman 2025-04-22 | Minor | $4.6 billion combines awards across restricted programs. The description says so. |
| Northrop Grumman 2026-01-27 | Minor | $4.0 billion similarly combines restricted-program awards. |
| Oracle 2024-06-11 | Minor | "More than $12.5 billion" across over 30 contracts is stored as 12.5. The description preserves the qualifier and aggregation. |
| Oracle 2026-03-10, reported revenue growth | Minor | Year-over-year comparison is implied by convention and the fact is labeled explicit. |
| Oracle 2026-03-10, constant-currency revenue growth | Minor | Same implied year-over-year comparison. |
| Boeing 2024-10-11 | Uncertain | The $9.97 loss per share is not identified as basic or diluted. The description discloses this. |
| Oracle 2024-06-11 | Uncertain | The 44% increase in remaining performance obligations is printed, but its year-over-year basis is inferred. The whole fact is labeled explicit. |
| Cadence 2026-04-27, guidance change | Additional minor | Previous operating cash flow of approximately $2,000 million is stored as an exact range. |
| L3Harris 2024-04-25, guidance change | Additional minor | A change from approximately 15% to greater than 15% loses both qualifiers in the numeric fields. |

Consistency across all 459 facts:

- **Units:** no unit or currency violations were found. There are 207 USD monetary or per-share facts and 252 percentage, percentage-point or basis-point facts without currency. No non-USD currency occurs, so other currencies remain untested.
- **Periods:** 418 facts are quarterly, 38 are annual or refer to a date, and three are HII long-term targets. No actual result was flagged for a nonquarterly period. Cadence 2025-07-28 and Lockheed Martin 2025-07-22 have backlog changes measured from year-end; their comparison field is empty and their descriptions explain the interval.
- **Actual versus guidance:** the previous audit found no actual result stored as guidance or guidance stored as actual. One Marvell actual-revenue quotation mentions guidance because it says actual revenue exceeded the midpoint of guidance; the fact is correctly an actual result. Long-term targets and near-term guidance still share the same original field.
- **Calculated values:** 336 facts are explicit and 123 are calculated. Six calculated margin changes with simple two-value quotations were recalculated and matched. Meta shows that calculations from rounded inputs can differ from calculations using the underlying financial statements. The single extraction-type field cannot separately describe a printed number and an inferred comparison period.

Details are in `extraction_v2/data/numerical_consistency.json`.

## Qualitative extraction

The original schema captured 35 of 187 material facts in five filings, and 34 of 39 facts within its defined fields. The revised schema adds demand, customer orders and cancellations, backlog, pricing and competition, operational constraints, supply chain, capacity and utilization, management outlook, material risks, and changes in business conditions.

Each fact requires a concise statement, a source quotation, an explicit or inferred label, a period, a positive, negative, mixed or unclear direction, novelty, and confidence. Novelty is `new`, `updated`, `repeated` or `unknown`, relative to the supplied earlier filings. Confidence describes how directly the source supports the statement, period and direction. High confidence requires a direct, unambiguous statement; medium allows some interpretation; low indicates vague, conflicting or indirect support. It is not a calibrated probability.

The five filings produced 69 qualitative facts: Boeing 14, Alphabet 15, L3Harris 22, Marvell 5 and Supermicro 13. Of these, 68 are explicit and one is inferred. Novelty is 24 new, 34 updated, 10 repeated and one unknown. Confidence is high for 40 and medium for 29.

Qualitative coverage still needs review:

- `changes_in_business_conditions` is the largest category, with 20 facts, and includes routine explanations of margins and cash flow.
- No fact was assigned to pricing and competitive pressure. Orders and backlog have one fact each.
- Supermicro's deferred revenue was placed under backlog changes, although deferred revenue and backlog are different measures.
- Some facts overlap, particularly Boeing's related charges and production plans.
- Several high-confidence facts include a business direction that may require interpretation.
- Novelty covers only the supplied SEC filings. Earnings calls, investor presentations and other announcements may contain earlier disclosures.
- The 69 facts have not been matched one by one to the previous 187-fact inventory, so no revised recall figure is claimed. Qualitative extraction has not been run on the other 35 filings.

The original deterministic tone labels, previously judged incorrect in 16 of 40 filings, remain unchanged in the historical pipeline.

## Timestamps

`sec_acceptance_utc`, `verified_public_availability_utc` and `pipeline_first_seen_utc` are separate fields. Verified public availability also stores its source. When no verified publication evidence exists, the time is null and `public_availability_status` is `unknown`.

For future filings, append verified publication evidence to `extraction_v2/data/future_publication_evidence.jsonl`:

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m extraction_v2.timestamps publication evidence.json
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m extraction_v2.timestamps first-seen ACCESSION
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m extraction_v2.timestamps show ACCESSION --filing-date YYYY-MM-DD --sec-acceptance YYYY-MM-DDTHH:MM:SS+00:00
```

The evidence file must contain `accession`, `published_at`, `source`, `source_kind`, `verified` and `verification_note`. The timestamp must include a time zone, and `verified` must be true. Allowed source kinds are `sec_dissemination`, `issuer_publication`, `newswire_publication` and `exchange_publication`. The program selects the earliest verified publication and keeps all evidence in the ledger.

All 386 historical events still have unknown public availability. Their exported first-seen times are also empty because the seven recorded first-seen observations belong to other filings. The eight earlier Curtiss-Wright announcements and two later Cadence amendments remain as documented in `reports/data_quality_audit.md`. Earlier-filing selection for this test uses SEC acceptance order because verified publication times are unavailable.

## Running and limitations

Run from `event-research/`:

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest extraction_v2.test_extraction_v2
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m extraction_v2.pipeline verify
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m extraction_v2.pipeline request ACCESSION guidance --output extraction_v2/data/requests/example.json
```

The test extractions were produced by AI agents following the revised prompts. `pipeline.py` also provides an optional API runner requiring `OPENAI_API_KEY` and `OPENAI_MODEL`; that API path was not run. The new package operates separately from the existing ingestion and modeling pipelines, and its source manifest currently covers the 40-filing sample. Future filings require adding those filings and their earlier documents to a source manifest.

Before using the revised extraction, complete the human review, correct the five unsupported quotations in a new output version, decide how to treat explicit changes without previous values, and test the frozen prompts on additional filings.
