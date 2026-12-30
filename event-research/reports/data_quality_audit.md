# Data quality audit: LLM extraction and historical event timing

The extracted numbers are accurate enough for exploratory research. Guidance direction needs revision before it is used as a historical comparison feature, and the qualitative extraction captures only a small part of each filing. All 386 events are assigned consistently with their SEC acceptance times and the US exchange calendar. The exact time at which each filing became public remains unknown.

This audit created separate files only. Existing data, code, backtests and results were left unchanged.

## Files

All machine-readable files are in `reports/data_quality_audit/`.

| Content | Files |
| --- | --- |
| Extraction audit | `extraction_audit.json`, `extraction_filing_audit.csv`, `extraction_numeric_audit.csv`, `extraction_guidance_magnitudes.csv`, `extraction_numeric_issues.csv`, `extraction_completeness_audit.csv`, `extraction_metrics.csv`, `extraction_guidance_classes.csv`, `extraction_confidence.csv` |
| Timestamp audit | `timestamp_audit.csv`, `first_seen_comparison.csv`, `timestamp_sensitivity.csv`, `sec_metadata_snapshot.json` |
| Unresolved or uncertain events | `unresolved_events.csv`, with high, medium and low priority |
| Recommended corrections, none applied | `recommended_corrections.csv` |
| Summary and saved source review | `summary.json`, `extraction_source_review.json` |

Scripts: `reports/data_quality_extraction_audit.py`, `reports/data_quality_timestamp_audit.py` and `reports/data_quality_build.py`.

## Existing manual audit

`data/audited_filings/audit_sheet.csv` has 852 rows. All 852 verdicts, all correction fields and all comments are blank. The backup copy also has no verdicts. This audit left that sheet unchanged.

The new source review was performed by AI agents. The original extractions were also produced by AI agents, so correlated errors are possible. These findings should be treated as a second review awaiting human adjudication.

# Part A: LLM extraction quality

The sample contains 40 purposively selected filings from 20 companies over six quarters. All 40 source-text hashes match the saved sample.

## 1. Guidance direction

Each filing was compared with the company's earlier available releases for the same metric and fiscal period. The original prompt asks the model to use only the current filing and to return `unclear` when that filing does not establish a change. It has no category for newly issued guidance. The audit therefore scores two questions separately:

- **Under the original prompt:** 36 of 40 labels are correct, 1 is incorrect and 3 are uncertain.
- **Against current and previous guidance:** 21 of 40 labels agree, 14 differ because of the schema or single-filing limitation, and 5 are incorrect.

The model marked 18 filings `unclear`. Of the reference labels, 14 are newly issued. Those 14 are inferred: no earlier forecast for the same period was found in the available releases. A company could still have issued one on an earnings call or in another document. No filing in the sample explicitly withdrew guidance, so this sample provides no evidence about withdrawal detection.

| Filing | LLM | Deterministic | Reference | Reference evidence |
| --- | --- | --- | --- | --- |
| AMD 2024-10-29 | unclear | not_found | newly_issued | inferred |
| AMD 2026-05-05 | unclear | not_found | newly_issued | inferred |
| ANET 2025-08-05 | unclear | not_found | newly_issued | inferred |
| ANET 2026-05-05 | unclear | not_found | newly_issued | inferred |
| AVGO 2024-06-12 | raised | raised | raised | explicit |
| AVGO 2025-09-04 | unclear | not_found | newly_issued | inferred |
| BA 2024-04-24 | not_disclosed | not_found | not_disclosed | unavailable |
| BA 2024-10-11 | not_disclosed | not_found | not_disclosed | unavailable |
| CDNS 2025-07-28 | mixed | raised | mixed | calculated |
| CDNS 2026-04-27 | mixed | raised | mixed | calculated |
| GOOGL 2024-10-29 | not_disclosed | not_found | not_disclosed | unavailable |
| GOOGL 2026-02-04 | unclear | not_found | newly_issued | inferred |
| HEI 2024-05-28 | unclear | raised | reaffirmed | explicit |
| HEI 2025-08-25 | unclear | not_found | reaffirmed | explicit |
| HII 2025-05-01 | maintained | reaffirmed | reaffirmed | explicit |
| HII 2026-02-05 | unclear | not_found | raised | calculated |
| INTC 2024-10-31 | unclear | not_found | newly_issued | inferred |
| INTC 2025-07-24 | unclear | not_found | newly_issued | inferred |
| LHX 2024-04-25 | raised | raised | raised | explicit |
| LHX 2024-10-24 | raised | raised | raised | explicit |
| LMT 2024-04-23 | maintained | reaffirmed | reaffirmed | explicit |
| LMT 2025-07-22 | lowered | reaffirmed | lowered | calculated |
| META 2025-04-30 | mixed | mixed | mixed | explicit |
| META 2025-07-30 | unclear | not_found | raised | calculated |
| MPWR 2024-05-01 | unclear | not_found | newly_issued | inferred |
| MPWR 2026-04-30 | unclear | not_found | newly_issued | inferred |
| MRVL 2025-05-06 | maintained | reaffirmed | reaffirmed | explicit |
| MRVL 2026-05-27 | raised | raised | raised | explicit |
| MSFT 2024-10-30 | not_disclosed | not_found | not_disclosed | unavailable |
| MSFT 2026-01-28 | not_disclosed | not_found | not_disclosed | unavailable |
| MU 2025-06-25 | unclear | not_found | newly_issued | inferred |
| MU 2026-03-18 | unclear | not_found | newly_issued | inferred |
| NOC 2025-04-22 | lowered | reaffirmed | lowered | calculated |
| NOC 2026-01-27 | maintained | not_found | newly_issued | inferred |
| ORCL 2024-06-11 | unclear | not_found | newly_issued | inferred |
| ORCL 2026-03-10 | raised | raised | raised | explicit |
| SMCI 2025-05-06 | lowered | lowered | lowered | calculated |
| SMCI 2026-05-05 | unclear | lowered | lowered | calculated |
| TDG 2025-08-05 | mixed | mixed | mixed | explicit |
| TDG 2026-04-14 | not_disclosed | not_found | not_disclosed | unavailable |

The evidence column describes the basis of the reference classification. Full current and previous guidance, previous accession numbers and supporting quotations are in `extraction_filing_audit.csv`.

Cases that differ from the historical reference:

- **NOC, 2026-01-27:** extracted as `maintained`, based on wording that the 2026 outlook was "consistent with the outlook provided in October". This was the first detailed numerical 2026 guidance in the available releases. The extraction notes acknowledge the ambiguity. The reference is newly issued, inferred.
- **SMCI, 2026-05-05:** extracted as `unclear`. Fiscal 2026 sales guidance changed from at least $40.0 billion in February to $38.9–$40.4 billion. The new midpoint, $39.65 billion, is below the previous minimum, indicating a reduction.
- **META, 2025-07-30:** extracted as `unclear`. Full-year expense guidance moved from $113–$118 billion to $114–$118 billion, and capital expenditure guidance moved from $64–$72 billion to $66–$72 billion. Numerically both ranges increased. Higher expenses do not imply better expected profit, and Meta described the changes as narrowing.
- **HEI, 2024-05-28 and 2025-08-25:** extracted as `unclear`. HEICO said it would "continue to forecast" strong operating cash flow and continued its sales outlook, which supports reaffirmed.
- **HII, 2026-02-05:** extracted as `unclear`. Its long-term 2030 revenue target rose from $15 billion to at least $16 billion, while its fiscal 2026 annual guidance was newly issued. This filing shows why one direction per filing is insufficient.

The previously reported six disagreements with deterministic rules are the six filings where the rules produced a different direction. A seventh filing, NOC 2026-01-27, has an LLM direction and no deterministic direction.

| Filing | LLM | Deterministic | Assessment |
| --- | --- | --- | --- |
| CDNS 2025-07-28 | mixed | raised | Mixed: revenue and non-GAAP measures rose while GAAP EPS and GAAP operating margin fell. |
| CDNS 2026-04-27 | mixed | raised | Mixed: revenue rose while EPS, margins and operating cash flow fell. |
| HEI 2024-05-28 | unclear | raised | Reaffirmed qualitative outlook. The deterministic label is incorrect. |
| LMT 2025-07-22 | lowered | reaffirmed | Lowered: EPS guidance fell from about $27.00–$27.30 to $21.70–$22.00; sales and cash flow were maintained. |
| NOC 2025-04-22 | lowered | reaffirmed | Lowered: adjusted EPS and segment operating income guidance fell. |
| SMCI 2026-05-05 | unclear | lowered | Lowered relative to February guidance. |

The deterministic rules sometimes capture a change that the LLM leaves unclear, and sometimes follow only part of a release. The controlled comparison used deterministic guidance features, whose errors therefore matter directly to those models.

## 2. Completeness of five filings

Five saved filings were read from beginning to end, including the 8-K and its earnings exhibit: BA 2024-10-11, GOOGL 2026-02-04, LHX 2024-10-24, MRVL 2025-05-06 and SMCI 2026-05-05. The inventory contains 187 material facts. A fact mentioned only in free-text notes is counted as partial because it is unavailable as a structured field.

| Filing | Identified facts | Fully captured, all material facts | Fully captured, within schema |
| --- | ---: | ---: | ---: |
| BA 2024-10-11, preliminary results | 23 | 2/23 (8.7%) | 2/2 |
| GOOGL 2026-02-04 | 55 | 7/55 (12.7%) | 6/6 |
| LHX 2024-10-24 | 61 | 10/61 (16.4%) | 10/12 |
| MRVL 2025-05-06, guidance update | 6 | 3/6 (50.0%) | 3/3 |
| SMCI 2026-05-05 | 42 | 13/42 (31.0%) | 13/16 |
| **Total** | **187** | **35/187 (18.7%)** | **34/39 (87.2%)** |

Another 12 facts were partially captured and 140 were missed. Giving partial facts half credit raises overall recall to 21.9%.

| Category | Identified facts | Captured | Partial | Missed |
| --- | ---: | ---: | ---: | ---: |
| demand | 16 | 0 | 0 | 16 |
| eps | 17 | 6 | 1 | 10 |
| guidance | 24 | 10 | 2 | 12 |
| margins | 44 | 15 | 2 | 27 |
| material risks | 26 | 0 | 5 | 21 |
| operational constraints | 14 | 0 | 1 | 13 |
| orders | 2 | 0 | 1 | 1 |
| revenue | 44 | 4 | 0 | 40 |

Most omissions follow from the extraction instructions. The prompt limits extraction to current-quarter, company-wide figures and has no structured fields for demand, operational constraints, material risks, segments or margin guidance. The broad recall figure therefore measures the coverage of the whole extraction design. It also depends on how finely facts are divided: Alphabet's regional and product revenue lines account for many separate items. Three of the five in-schema omissions were optional calculations or related margin figures. These five filings were selected to cover different event types and are too few to estimate recall precisely for all 386 events.

## 3. Numerical accuracy

| Check | Result |
| --- | --- |
| Numerical facts reviewed | 459 |
| Material numerical errors found | 0 |
| Facts with minor issues | 9 |
| Facts with uncertain interpretation | 2 |
| Facts with no issue found | 448/459 (97.6%) |
| SEC XBRL agreement | 129/129 comparable facts |
| Separate guidance-change records | 38, with 2 minor issues |

- **Values, units and currency:** 207 facts are monetary or per-share amounts, all in USD. The other 252 are percentages, percentage points or basis points and correctly have no currency. No scale error between thousands, millions and billions was found. Because every monetary fact is in USD, the sample does not test currency preservation across currencies.
- **Fiscal period:** no material period error was found. HII's 2026-02-05 release repeats a $147 million training contract first disclosed in May 2025; the extraction labels it as a full-year 2025 item, but a downstream feature could still count it twice.
- **Actual versus guidance:** 358 facts are current actual results or changes, 73 are revenue or EPS guidance, and 28 are orders or backlog. No actual result was found stored as guidance, or vice versa. HII stores long-term 2030 revenue targets as revenue guidance, while its near-term revenue guidance is disclosed by business and was omitted.
- **Explicit versus calculated:** 336 facts are explicit and 123 are calculated. None is labeled inferred. Oracle's 2024-06-11 extraction records a 44% increase in remaining performance obligations as explicit and year over year; the 44% is printed, but the year-over-year comparison is inferred.
- **Qualifiers:** some numeric fields lose approximations and inequalities. Oracle's "more than $12.5 billion" is stored as 12.5, although its description preserves the qualifier.
- **Ambiguous source:** Boeing's preliminary 2024-10-11 loss per share of $9.97 was stored as EPS. The filing does not say whether it is basic or diluted, and the extraction discloses this.

SEC XBRL covers only 129 of 459 facts (28.1%), mainly GAAP actuals. It covers none of the extracted guidance. The XBRL check also allows rounding tolerance and comes from later quarterly or annual reports.

## 4. Novelty, tone and event type

**Novelty.** All 40 filings are labeled `new`. Each is defensible under the prompt, which calls a filing new when it reports results or guidance for the first time. The label does not distinguish a fully new announcement from a partial restatement. Marvell's 2025-05-06 release reaffirmed its $1.875 billion revenue midpoint and narrowed the range from ±5% to ±2%; the extraction itself notes that novelty could be read either way. The separate deterministic `event_novelty` score varies across the sample, from 0.372 to 0.820, and measures textual difference from earlier releases.

**Tone.** The LLM schema has no tone field. Tone comes from keyword counts in `eventkit/extract.py`. Of 40 deterministic tone labels, 19 were judged correct, 16 incorrect and 5 uncertain. The rule returns `mixed` both when positive and negative words balance and when no counted words appear. It also ignores words such as "loss" and "charges".

**Event type.** The LLM classified 37 filings as earnings releases, 2 as preliminary results and 1 as a guidance update. Thirty-nine classifications were judged correct. SMCI 2026-05-05 is uncertain: it contains full financial statements, but the company says the results are preliminary and that an independent Board review of export-control issues could affect them. The deterministic rules chose `earnings` for only 2 of the 37 earnings releases and `guidance` for 27, because guidance wording takes priority. The controlled model also uses secondary event-type indicators, which reduces the effect of this priority rule.

## 5. Confidence calibration

| Confidence | Filings | Numerical facts | Material numerical errors | Filings with an LLM error under the prompt | Filings with an LLM error against historical reference |
| --- | ---: | ---: | ---: | ---: | ---: |
| High | 38 | 433 | 0 | 0 | 4 |
| Medium | 2 | 26 | 0 | 1 | 1 |

The two medium-confidence filings are NOC 2026-01-27 and ORCL 2024-06-11. NOC contains the clearest guidance error, so medium confidence did flag one problematic filing. Four high-confidence filings still differ from historical guidance, and all five fully reviewed filings were high confidence despite their omissions. With only two medium-confidence filings and no low-confidence filings, calibration cannot be established. Confidence is a categorical self-assessment with no stated probability, so a Brier score would require inventing a mapping.

## 6. Precision and recall

| Measure | Result | Scope |
| --- | --- | --- |
| Numerical precision, material errors only | 459/459 (100%) | 40 filings |
| Numerical precision, counting minor and uncertain issues against it | 448/459 (97.6%) | 40 filings |
| Numerical precision in fully reviewed filings | 31/31 (100%) | 5 filings |
| Recall within the extraction schema | 34/39 (87.2%) | 5 filings |
| Recall of all identified material facts | 35/187 (18.7%) | 5 filings |

Guidance precision and recall by class are in `extraction_guidance_classes.csv`. Every extracted `raised` label (5/5) and every extracted `lowered` label (3/3) was correct. Those labels recovered 5 of 7 raised filings and 3 of 4 lowered filings.

Recall was measured only for the five fully reviewed filings. Wilson intervals in `extraction_metrics.csv` assume independent facts; facts from the same filing are correlated, so the actual uncertainty is wider.

A matching quotation shows only that the quoted words exist in the filing. It does not show that the value was assigned to the correct field, period or meaning. An omitted fact has no quotation to check, so deleting facts leaves the quotation match rate unchanged. The previous planted-error test illustrates this: it caught 38/39 incorrect values and 38/39 incorrect units, and it did not detect deleted facts.

## 7. Systematic errors

1. **Single-filing guidance decisions hide changes.** AMD 2024-10-29 issued fourth-quarter revenue guidance of about $7.5 billion and was labeled `unclear`. SMCI 2026-05-05 reduced its annual sales outlook relative to February and was also labeled `unclear`.
2. **One label compresses several guidance measures.** Cadence, Lockheed Martin, Northrop Grumman and HII changed some measures while maintaining or moving others in the opposite direction.
3. **Qualitative business information is omitted.** Boeing's 2024-10-11 release described the IAM work stoppage and delayed 777 deliveries. Its structured extraction contains only preliminary revenue and loss per share. Supermicro's 2026-05-05 release reported $6.6 billion of cash used in operations during the quarter; this is absent from its structured facts.
4. **Keyword tone misreads adverse results.** Lockheed Martin's 2025-07-22 release reported $1.6 billion of program losses and a decline in diluted EPS from $6.85 to $1.46. Its deterministic tone is positive.
5. **Document-level novelty treats repeated and new information alike.** Marvell reaffirmed a previous midpoint, and HII repeated an earlier contract; both filings are labeled `new`.
6. **Numeric representation loses bounds and approximations.** Examples are Oracle's "more than $12.5 billion" and L3Harris's adjusted segment operating margin guidance of ">15%".

# Part B: Historical event timestamps

## Sources and method

The audit covers all 386 events, from 35 companies, filed between 2024-01-18 and 2026-09-30. Acceptance times and filing dates were checked against SEC submissions metadata retrieved on 2026-12-28 at 06:46 UTC and against the acceptance headers saved with the filings. All 386 agree across these sources.

An independently constructed NYSE calendar, including holidays, early closes and the January 9, 2025 closure, matches every SPY trading day in the price data from 2023-06-01 to 2026-12-24. The reaction day is the first session with at least 30 minutes remaining. The decision is assumed to occur at that session's close, and the controlled comparison enters at the following open.

SEC filing dates, acceptance times and public availability are separate concepts. Under [17 CFR 232.13](https://www.ecfr.gov/current/title-17/section-232.13), the filing date is an administrative date. SEC metadata records acceptance, and neither the submissions data nor the SEC filing index establishes an exact dissemination time. The exact public availability field is therefore empty for all 386 events and marked uncertain. The dataset's `sec_public_at` equals acceptance for every event, and `available_at` adds an assumed 15 minutes.

## Results

| Check | Result |
| --- | --- |
| Reaction day consistent with SEC acceptance | 386/386 |
| Decision and entry times consistent in the controlled panel | 341/341 |
| Decision and entry times consistent in the original Method A panel | 375/375 reaction days and entries |
| Pre-market | 134 |
| During market hours | 0 |
| After hours | 252 |
| Accepted on a weekend or market holiday | 0 |
| Decision before SEC acceptance | 0 |
| Decision before recorded assumed availability | 0 |
| Shortest time from acceptance to decision | 6 hours 51 minutes |
| Median time from acceptance to decision | 23 hours 43 minutes |

Times were converted to America/New_York: 260 events fall in daylight time (UTC−4) and 126 in standard time (UTC−5).

The event table's `entry_session` is the first open after the filing. For all 386 events, this is one session earlier than the entry used by the controlled comparison and Method A. The separate `out/earnings_study.csv` uses that earlier open for all 386 events. This is a different study convention and should be kept in mind when comparing results.

## Edge cases

- **Near the open:** one filing, SMCI on 2025-10-23, was accepted within 30 minutes before the open, at 09:09:02 ET. It was assigned to the same day, with the decision at 16:00.
- **Near the close:** 225 filings were accepted within 30 minutes after the close. The closest was MU on 2024-12-18 at 16:00:20 ET, assigned to 2024-12-19. All 225 were after the close.
- **After hours:** all 252 after-hours filings were assigned to the next trading session.
- **Weekends and holidays:** two filings crossed a weekend. CRS was filed Friday 2024-05-03 and assigned to Monday 2024-05-06; it is marked stale and excluded. BA was filed Friday 2024-10-11 and assigned to Monday 2024-10-14. No event was accepted on a holiday, crossed a market holiday or fell on an early-close day, so these cases remain untested by the observed data.
- **Multiple filings:** no company has two primary events on the same day or the same reaction day. Thirteen events merge multiple filings. Twenty-three events have another current report from the same company on the same SEC day. Twelve of these events have 13 additional unlinked current reports, ten of which were accepted before the decision. These can confound the price reaction; for example, Marvell filed additional reports on 2025-12-02.
- **Non-US companies:** all 386 events concern securities listed on NYSE or Nasdaq, so the US calendar applies. TSM, ASML and ARM are in the wider universe but have no events in this dataset. Foreign-exchange calendars were therefore unnecessary here and remain untested.
- **Earlier announcements:** 15 filings refer to an announcement on an earlier date. Eleven CRS events are marked stale and excluded from the panel, including four where the earlier earnings call made the filing stale. Eight CW events remain.

## Events with specific timing concerns

| Company | Accession | SEC acceptance (New York) | Reaction day | Evaluated | Concern |
| --- | --- | --- | --- | --- | --- |
| CW | 0001157523-24-000252 | 2024-02-15 07:30:23 | 2024-02-15 | no | Company announced results on 2024-02-14 |
| CDNS | 0000813672-24-000083 | 2024-04-22 16:02:59 | 2024-04-23 | no | Amendment 0000813672-24-000091 accepted 2024-04-23 17:17:10 ET |
| CW | 0000026324-24-000009 | 2024-05-02 07:30:23 | 2024-05-02 | no | Company announced results on 2024-05-01 |
| CW | 0000026324-24-000035 | 2024-08-08 07:30:39 | 2024-08-08 | no | Company announced results on 2024-08-07 |
| CW | 0000026324-24-000046 | 2024-10-31 07:30:29 | 2024-10-31 | yes | Company announced results on 2024-10-30; [scheduled after the close](https://curtisswright.com/news/press-releases/news-release-details/2024/Curtiss-Wright-to-Announce-Third-Quarter-2024-Financial-Results) |
| CW | 0000026324-25-000008 | 2025-02-13 07:30:30 | 2025-02-13 | yes | Company announced results on 2025-02-12 |
| CDNS | 0000813672-25-000016 | 2025-02-18 16:04:08 | 2025-02-19 | yes | Amendment 0000813672-25-000018 accepted 2025-02-19 19:03:53 ET |
| CW | 0001628280-26-007480 | 2026-02-12 07:30:14 | 2026-02-12 | yes | Company announced results on 2026-02-11; [scheduled after the close](https://curtisswright.com/news/press-releases/news-release-details/2026/Curtiss-Wright-To-Announce-Fourth-Quarter-And-Full-year-2025-Financial-Results) |
| CW | 0001628280-26-031693 | 2026-05-07 07:30:33 | 2026-05-07 | yes | Company announced results on 2026-05-06; [scheduled after the close](https://www.financialcontent.com/article/publisher/Curtiss-Wright%20Corporation) |
| CW | 0001628280-26-053847 | 2026-08-06 07:30:37 | 2026-08-06 | yes | Company announced results on 2026-08-05; [scheduled after the close](https://curtisswright.com/news/press-releases/news-release-details/2026/Curtiss-Wright-to-Announce-Second-Quarter-2026-Financial-Results) |

The two CDNS amendments arrived after the decision. The previous controlled comparison found that model inputs came from the primary filings, so these links indicate a risk in event metadata rather than demonstrated leakage into model features. The February 2025 CDNS amendment also shows why filing dates and timestamps differ: it was accepted on February 19 at 19:03 ET and has a filing date of February 20.

Curtiss-Wright's filings say the company issued its results on the previous day. For four of the eight CW events, company scheduling announcements said the results were expected after the close on that previous day. If released as scheduled, those four have the correct reaction day. The other four remain less certain. None of these earlier announcements indicates that the strategy acted before the information was public.

## Pipeline first-seen times

`data/first_seen.csv` contains seven observations, all recorded on 2026-12-27 for filings from 2026-12-14 through 2026-12-23. None of the seven appears among the 386 events or their linked filings. These records show when the pipeline later observed a filing. They provide no historical publication time for the audited events.

## Decisions before public availability

No event has a confirmed decision before SEC acceptance or before its recorded assumed availability. Because exact dissemination times are unavailable, the metadata cannot prove that all 386 decisions followed public availability. The large gap between acceptance and decision makes a violation unlikely under normal dissemination: delaying every filing by 60 minutes changes no reaction day.

A hypothetical 24-hour delay would change 384 reaction days. That scenario is severe and is included only as a stress test in the machine-readable output. The two CDNS events are the only cases where some linked document was definitely unavailable at the decision.

## Effect on existing backtests

Ten events have a specific timing concern. Nine are in the controlled panel and six are among the 278 evaluated events. The following calculation removes those six from the saved predictions and trades without refitting the models.

| Model | ROC-AUC, all | ROC-AUC, excluding flagged | Change | Flagged trades | Flagged net P&L |
| --- | ---: | ---: | ---: | ---: | ---: |
| ridge_A | 0.600 | 0.599 | -0.0007 | 6 | $7,291 |
| ridge_B | 0.510 | 0.508 | -0.0021 | 4 | $819 |
| ridge_C | 0.481 | 0.486 | +0.0051 | 6 | $-12,232 |
| ridge_D | 0.537 | 0.538 | +0.0013 | 6 | $-6,936 |
| original_ridge | 0.586 | 0.584 | -0.0016 | 6 | $7,291 |
| original_bayes | 0.585 | 0.584 | -0.0016 | 3 | $13,450 |
| original_ml | 0.506 | 0.498 | -0.0082 | 6 | $28,842 |
| method_a | 0.577 | 0.574 | -0.0030 | 6 | $29,536 |

Removing the flagged events changes ROC-AUC by at most 0.0082 among these models. The flagged events are therefore unlikely to explain the overall result. Their trades are large enough to affect the dollar profit of a weakly profitable model: ridge B made $13,714 in total, while its four flagged trades had absolute profits and losses totaling $26,248. This check does not measure the effect of retraining or of an unknown dissemination problem affecting many events.

# Part C: Final assessment

1. **Is numerical extraction reliable enough for research?** Yes, for exploratory research on the numerical fields covered by the schema. No material numerical error was found in 459 facts. The evidence comes from 40 selected filings and an AI-assisted review, so human checks and checks on the remaining filings are still needed before production use.

2. **Is guidance extraction reliable enough?** It is reliable when the current filing explicitly states a change. It is insufficient as a complete measure of guidance changes: only 21 of 40 labels match the historical reference. The deterministic guidance features used in the existing models also contain clear errors.

3. **Is qualitative extraction sufficiently complete and discriminative?** No. The five fully reviewed filings yielded 18.7% of identified material facts. Demand, operational constraints and material risks have no dedicated structured fields. LLM event types are mostly accurate, while deterministic tone was incorrect in 16 of 40 filings.

4. **Should confidence and novelty be used?** Exclude the LLM confidence and LLM novelty fields from predictive models. Novelty is constant, and confidence is high in 38 of 40 filings. Confidence can remain a weak flag for human review. The separate deterministic textual-novelty score varies and can be tested independently, with its meaning documented.

5. **Are historical event timestamps sufficiently reliable?** They are sufficiently reliable for daily-bar exploratory research that decides at the reaction-day close and enters at the next open. They are insufficient for intraday studies or for any analysis requiring exact publication times.

6. **How many events have uncertain or potentially incorrect timing?** All 386 have an unknown exact public availability time. Ten of those have a specific additional concern: eight earlier CW announcements and two later CDNS amendments. Six of the ten are in the evaluated sample. No reaction day conflicts with SEC acceptance.

7. **What errors could materially distort the current model comparison?** The existing controlled comparison used deterministic filing features, so LLM extraction errors did not directly affect it. The more relevant risks are incorrect deterministic guidance and tone, sparse fundamental features (43.4% of evaluated cells missing), omission of qualitative risks and demand, and the original strategies' use of raw returns for training while evaluating SPY-adjusted returns. Later amendments create a potential leakage path. The LLM itself was run retrospectively in December 2026, and future tests of LLM features should consider that a model may know subsequent outcomes. Correct extraction also does not establish predictive value.

8. **Is the current sample suitable for exploratory feature testing?** Yes, with the limitations above. The 40 filings can support exploratory tests of numerical features. They are too few, and too selectively chosen, for a confirmatory model comparison. The 278 evaluated events have already been examined several times.

9. **What should be fixed before the controlled comparison?** The controlled comparison has already been run. Before another one, adjudicate the disputed guidance labels, add per-metric guidance and a newly issued category, add structured qualitative fields, exclude constant LLM features, enforce point-in-time handling of amendments, use a consistent training target, and freeze a new configuration. If LLM features are to be modeled, extract them for the full training and evaluation history.

10. **What additional validation would improve confidence?** Have two independent human reviewers label at least 60 additional randomly selected filings, stratified by company, quarter, sector and event type, and fully inventory at least 20 of them for recall. Include all disagreements and deliberately collect rare cases such as withdrawn guidance, intraday filings and amendments. For calibration, collect at least 30 filings at each confidence level if the model produces them. If 60 independent filings show no filing-level error, the approximate upper 95% bound on the error rate is 5%; with 300 it is 1%. For predictive testing, reserve several hundred future events and evaluate a single frozen hypothesis.

## Recommended corrections

The full list, with reasons and priority, is in `reports/data_quality_audit/recommended_corrections.csv`. None has been applied.
