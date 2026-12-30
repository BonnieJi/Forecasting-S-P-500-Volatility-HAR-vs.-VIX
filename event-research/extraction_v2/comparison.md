# Comparison of original and proposed extraction

Both versions were tested on the same 40 filings. The proposed results are provisional until a human reviewer checks them. This comparison measures extraction output only.

The original extraction gives one guidance direction per filing. The proposed extraction gives one per metric and fiscal period. The proposed filing summary below is an auxiliary label used only for comparison; inspect the individual items in `extraction_v2/data/comparison/guidance_items.csv`.

The reference column comes from the previous AI-assisted audit. That audit inferred newly issued guidance when no earlier forecast was found. The proposed rules use `unknown` when previous guidance is unavailable, unless the company explicitly announces an initiation. Agreement with that reference is therefore affected by this change in definition.

- Original filing labels matching the previous audit reference: 21/40.
- Proposed filing summaries matching the previous audit reference: 19/40.
- Proposed guidance items: 501; previous comparable guidance found for 272.

| Filing | Original | Previous audit reference | Proposed summary | Proposed item directions |
| --- | --- | --- | --- | --- |
| AMD 2024-10-29 | unclear | newly_issued | unclear | unclear: 1; unknown: 9 |
| AMD 2026-05-05 | unclear | newly_issued | unknown | unknown: 9 |
| ANET 2025-08-05 | unclear | newly_issued | unknown | unknown: 3 |
| ANET 2026-05-05 | unclear | newly_issued | unknown | unknown: 3 |
| AVGO 2024-06-12 | raised | raised | raised | raised: 3; unknown: 2 |
| AVGO 2025-09-04 | unclear | newly_issued | unknown | unknown: 6 |
| BA 2024-04-24 | not_disclosed | not_disclosed | not_disclosed | none |
| BA 2024-10-11 | not_disclosed | not_disclosed | unknown | unknown: 3 |
| CDNS 2025-07-28 | mixed | mixed | mixed | lowered: 5; raised: 20; unclear: 7; unknown: 12 |
| CDNS 2026-04-27 | mixed | mixed | mixed | lowered: 16; raised: 13; unclear: 3; unknown: 11 |
| GOOGL 2024-10-29 | not_disclosed | not_disclosed | not_disclosed | none |
| GOOGL 2026-02-04 | unclear | newly_issued | unknown | unknown: 1 |
| HEI 2024-05-28 | unclear | reaffirmed | reaffirmed | reaffirmed: 3; unclear: 1 |
| HEI 2025-08-25 | unclear | reaffirmed | reaffirmed | reaffirmed: 1; unclear: 2 |
| HII 2025-05-01 | maintained | reaffirmed | reaffirmed | reaffirmed: 13; unclear: 7; unknown: 5 |
| HII 2026-02-05 | unclear | raised | mixed | lowered: 21; raised: 9; unclear: 6; unknown: 28 |
| INTC 2024-10-31 | unclear | newly_issued | mixed | lowered: 5; raised: 1; unclear: 6; unknown: 12 |
| INTC 2025-07-24 | unclear | newly_issued | raised | raised: 1; reaffirmed: 2; unclear: 7; unknown: 9 |
| LHX 2024-04-25 | raised | raised | mixed | lowered: 1; raised: 3; reaffirmed: 1; unclear: 16 |
| LHX 2024-10-24 | raised | raised | raised | raised: 6; unclear: 16; unknown: 1 |
| LMT 2024-04-23 | maintained | reaffirmed | reaffirmed | reaffirmed: 13 |
| LMT 2025-07-22 | lowered | lowered | mixed | lowered: 3; raised: 2; reaffirmed: 4; unclear: 4; unknown: 2 |
| META 2025-04-30 | mixed | mixed | mixed | lowered: 1; raised: 1; unclear: 1; unknown: 3 |
| META 2025-07-30 | unclear | raised | raised | raised: 2; unclear: 2; unknown: 8 |
| MPWR 2024-05-01 | unclear | newly_issued | unknown | unknown: 12 |
| MPWR 2026-04-30 | unclear | newly_issued | unclear | unclear: 1; unknown: 11 |
| MRVL 2025-05-06 | maintained | reaffirmed | reaffirmed | reaffirmed: 1 |
| MRVL 2026-05-27 | raised | raised | unclear | unclear: 1; unknown: 12 |
| MSFT 2024-10-30 | not_disclosed | not_disclosed | not_disclosed | none |
| MSFT 2026-01-28 | not_disclosed | not_disclosed | not_disclosed | none |
| MU 2025-06-25 | unclear | newly_issued | unclear | unclear: 2; unknown: 11 |
| MU 2026-03-18 | unclear | newly_issued | unknown | unknown: 10 |
| NOC 2025-04-22 | lowered | lowered | lowered | lowered: 2; reaffirmed: 2; unclear: 8 |
| NOC 2026-01-27 | maintained | newly_issued | unknown | unknown: 13 |
| ORCL 2024-06-11 | unclear | newly_issued | unknown | unknown: 4 |
| ORCL 2026-03-10 | raised | raised | reaffirmed | reaffirmed: 2; unknown: 10 |
| SMCI 2025-05-06 | lowered | lowered | lowered | lowered: 1; unknown: 10 |
| SMCI 2026-05-05 | unclear | lowered | unclear | unclear: 1; unknown: 8 |
| TDG 2025-08-05 | mixed | mixed | mixed | lowered: 6; raised: 9; reaffirmed: 2; unclear: 5; unknown: 1 |
| TDG 2026-04-14 | not_disclosed | not_disclosed | not_disclosed | none |

## Guidance items with a comparable previous value

| Filing | Metric and period | Previous | Current | Proposed direction | Comparison |
| --- | --- | --- | --- | --- | --- |
| AMD 2024-10-29 | effective_tax_rate, non-GAAP; fiscal 2024 | 13 percent | 13 percent | unclear | calculated |
| AVGO 2024-06-12 | revenue, GAAP; fiscal 2024 | ~50 billion USD | ~51 billion USD | raised | explicit |
| AVGO 2024-06-12 | revenue_growth_yoy, GAAP; fiscal 2024 | 40 percent | 42 percent | raised | calculated |
| AVGO 2024-06-12 | adjusted_ebitda_margin, non-GAAP; fiscal 2024 | ~60 percent | ~61 percent | raised | explicit |
| CDNS 2025-07-28 | revenue; fiscal 2025 | 5,150 to 5,230 million USD | 5,210 to 5,270 million USD | raised | explicit |
| CDNS 2025-07-28 | revenue_growth_yoy; fiscal 2025 | 11 to 13 percent | 12 to 14 percent | raised | explicit |
| CDNS 2025-07-28 | revenue_cagr_3_year; fiscal 2025 | ~13 percent | ~14 percent | raised | calculated |
| CDNS 2025-07-28 | operating_margin, GAAP; fiscal 2025 | 30.25 to 31.25 percent | 28.5 to 29.5 percent | lowered | calculated |
| CDNS 2025-07-28 | operating_margin, non-GAAP; fiscal 2025 | 43.25 to 44.25 percent | 43.5 to 44.5 percent | raised | explicit |
| CDNS 2025-07-28 | operating_margin_adjusted_for_stock_based_compensation, non-GAAP; fiscal 2025 | 34.75 percent | 35.2 percent | raised | calculated |
| CDNS 2025-07-28 | operating_income, GAAP; fiscal 2025 | 1,621 million USD | 1,520 million USD | lowered | calculated |
| CDNS 2025-07-28 | operating_income, non-GAAP; fiscal 2025 | 2,271 million USD | 2,306 million USD | raised | calculated |
| CDNS 2025-07-28 | operating_income_adjusted_for_stock_based_compensation, non-GAAP; fiscal 2025 | 1,805 million USD | 1,844 million USD | raised | calculated |
| CDNS 2025-07-28 | operating_expenses, GAAP; fiscal 2025 | ~3,569 million USD | ~3,720 million USD | raised | calculated |
| CDNS 2025-07-28 | operating_expenses, non-GAAP; fiscal 2025 | ~2,919 million USD | ~2,934 million USD | raised | calculated |
| CDNS 2025-07-28 | operating_expense_growth_yoy, GAAP; fiscal 2025 | ~8 percent | ~13 percent | raised | calculated |
| CDNS 2025-07-28 | operating_expense_growth_yoy, non-GAAP; fiscal 2025 | ~9 percent | ~10 percent | raised | calculated |
| CDNS 2025-07-28 | stock_based_compensation_percent_of_revenue; fiscal 2025 | -9 percent | -8.8 percent | raised | calculated |
| CDNS 2025-07-28 | net_income, GAAP; fiscal 2025 | 1,154 to 1,181 million USD | 1,087 to 1,114 million USD | lowered | calculated |
| CDNS 2025-07-28 | net_income, non-GAAP; fiscal 2025 | 1,844 to 1,871 million USD | 1,877 to 1,904 million USD | raised | calculated |
| CDNS 2025-07-28 | diluted_eps, GAAP; fiscal 2025 | 4.21 to 4.31 per_share USD | 3.97 to 4.07 per_share USD | lowered | calculated |
| CDNS 2025-07-28 | diluted_eps, non-GAAP; fiscal 2025 | 6.73 to 6.83 per_share USD | 6.85 to 6.95 per_share USD | raised | explicit |
| CDNS 2025-07-28 | diluted_eps_growth_yoy, GAAP; fiscal 2025 | 9 to 12 percent | 3 to 6 percent | lowered | calculated |
| CDNS 2025-07-28 | diluted_eps_growth_yoy, non-GAAP; fiscal 2025 | 13 to 14 percent | 15 to 16 percent | raised | calculated |
| CDNS 2025-07-28 | diluted_eps_cagr_3_year, non-GAAP; fiscal 2025 | 17 percent | 17 percent | unclear | calculated |
| CDNS 2025-07-28 | operating_cash_flow, GAAP; fiscal 2025 | 1,600 to 1,700 million USD | 1,650 to 1,750 million USD | raised | explicit |
| CDNS 2025-07-28 | capital_expenditures; fiscal 2025 | ~150 million USD | ~160 million USD | raised | calculated |
| CDNS 2025-07-28 | other_income_and_expense, GAAP; fiscal 2025 | -57 to -43 million USD | -9 to 11 million USD | raised | calculated |
| CDNS 2025-07-28 | other_income_and_expense, non-GAAP; fiscal 2025 | -54 to -40 million USD | -52 to -32 million USD | raised | calculated |
| CDNS 2025-07-28 | tax_rate, GAAP; fiscal 2025 | ~26 percent | ~28 percent | raised | calculated |
| CDNS 2025-07-28 | tax_rate, non-GAAP; fiscal 2025 | 16.5 percent | 16.5 percent | unclear | calculated |
| CDNS 2025-07-28 | recurring_revenue_percent_of_revenue; fiscal 2025 | ~80 percent | ~80 percent | unclear | calculated |
| CDNS 2025-07-28 | revenue_from_beginning_backlog_percent; fiscal 2025 | ~70 percent | ~70 percent | unclear | calculated |
| CDNS 2025-07-28 | weighted_average_diluted_shares; fiscal 2025 | 273,000,000 to 275,000,000 count | 273,000,000 to 275,000,000 count | unclear | calculated |
| CDNS 2025-07-28 | days_sales_outstanding; fiscal 2025 | ~50 count | ~50 count | unclear | calculated |
| CDNS 2025-07-28 | share_repurchases_percent_of_free_cash_flow, non-GAAP; fiscal 2025 | >= 50 percent | >= 50 percent | unclear | calculated |
| CDNS 2026-04-27 | revenue; fiscal 2026 | 5,900 to 6,000 million USD | 6,125 to 6,225 million USD | raised | explicit |
| CDNS 2026-04-27 | revenue_growth_yoy; fiscal 2026 | 11 to 13 percent | 16 to 18 percent | raised | explicit |
| CDNS 2026-04-27 | revenue_cagr_3_year; fiscal 2026 | ~13 percent | ~15 percent | raised | calculated |
| CDNS 2026-04-27 | operating_margin, GAAP; fiscal 2026 | 31.75 to 32.75 percent | 27.5 to 28.5 percent | lowered | calculated |
| CDNS 2026-04-27 | operating_margin, non-GAAP; fiscal 2026 | 44.75 to 45.75 percent | 43.5 to 44.5 percent | lowered | calculated |
| CDNS 2026-04-27 | operating_margin_adjusted_for_stock_based_compensation, non-GAAP; fiscal 2026 | 35.9 percent | 34.8 percent | lowered | calculated |
| CDNS 2026-04-27 | operating_income, GAAP; fiscal 2026 | 1,910 million USD | 1,754 million USD | lowered | calculated |
| CDNS 2026-04-27 | operating_income, non-GAAP; fiscal 2026 | 2,692 million USD | 2,717 million USD | raised | calculated |
| CDNS 2026-04-27 | operating_income_adjusted_for_stock_based_compensation, non-GAAP; fiscal 2026 | 2,135 million USD | 2,148 million USD | raised | calculated |
| CDNS 2026-04-27 | operating_expenses, GAAP; fiscal 2026 | 4,040 million USD | 4,421 million USD | raised | calculated |
| CDNS 2026-04-27 | operating_expenses, non-GAAP; fiscal 2026 | 3,258 million USD | 3,458 million USD | raised | calculated |
| CDNS 2026-04-27 | operating_expense_growth_yoy, GAAP; fiscal 2026 | ~6 percent | ~16 percent | raised | calculated |
| CDNS 2026-04-27 | operating_expense_growth_yoy, non-GAAP; fiscal 2026 | ~11 percent | ~18 percent | raised | calculated |
| CDNS 2026-04-27 | stock_based_compensation_percent_of_revenue; fiscal 2026 | -9.4 percent | -9.2 percent | raised | calculated |
| CDNS 2026-04-27 | net_income, GAAP; fiscal 2026 | 1,355 to 1,382 million USD | 1,212 to 1,239 million USD | lowered | calculated |
| CDNS 2026-04-27 | net_income, non-GAAP; fiscal 2026 | 2,203 to 2,230 million USD | 2,167 to 2,194 million USD | lowered | calculated |
| CDNS 2026-04-27 | diluted_eps, GAAP; fiscal 2026 | 4.95 to 5.05 per_share USD | 4.39 to 4.49 per_share USD | lowered | calculated |
| CDNS 2026-04-27 | diluted_eps, non-GAAP; fiscal 2026 | 8.05 to 8.15 per_share USD | 7.85 to 7.95 per_share USD | lowered | calculated |
| CDNS 2026-04-27 | diluted_eps_growth_yoy, GAAP; fiscal 2026 | 22 to 24 percent | 8 to 11 percent | lowered | calculated |
| CDNS 2026-04-27 | diluted_eps_growth_yoy, non-GAAP; fiscal 2026 | 13 to 14 percent | 10 to 11 percent | lowered | calculated |
| CDNS 2026-04-27 | diluted_eps_cagr_3_year, non-GAAP; fiscal 2026 | 16 percent | 15 percent | lowered | calculated |
| CDNS 2026-04-27 | operating_cash_flow, GAAP; fiscal 2026 | ~2,000 million USD | 1,875 to 1,975 million USD | lowered | calculated |
| CDNS 2026-04-27 | capital_expenditures; fiscal 2026 | ~210 million USD | ~240 million USD | raised | calculated |
| CDNS 2026-04-27 | other_income_and_expense, GAAP; fiscal 2026 | -43 to -33 million USD | -101 to -81 million USD | lowered | calculated |
| CDNS 2026-04-27 | other_income_and_expense, non-GAAP; fiscal 2026 | -43 to -33 million USD | -115 to -95 million USD | lowered | calculated |
| CDNS 2026-04-27 | tax_rate, GAAP; fiscal 2026 | ~27 percent | ~26 percent | lowered | calculated |
| CDNS 2026-04-27 | tax_rate, non-GAAP; fiscal 2026 | 16.5 percent | 16.5 percent | unclear | calculated |
| CDNS 2026-04-27 | recurring_revenue_percent_of_revenue; fiscal 2026 | ~80 percent | ~80 percent | unclear | calculated |
| CDNS 2026-04-27 | revenue_from_beginning_backlog_percent; fiscal 2026 | ~67 percent | ~66 percent | lowered | calculated |
| CDNS 2026-04-27 | weighted_average_diluted_shares; fiscal 2026 | 272,500,000 to 274,500,000 count | 275,000,000 to 277,000,000 count | raised | calculated |
| CDNS 2026-04-27 | days_sales_outstanding; fiscal 2026 | ~55 count | ~65 count | raised | calculated |
| CDNS 2026-04-27 | share_repurchases_percent_of_free_cash_flow, non-GAAP; fiscal 2026 | ~50 percent | ~50 percent | unclear | calculated |
| HEI 2024-05-28 | operating_cash_flow, GAAP; fiscal 2024 | HEICO forecasts strong operating cash flow for fiscal 2024. | HEICO forecasts strong operating cash flow for fiscal 2024. | reaffirmed | explicit |
| HEI 2024-05-28 | revenue_growth (Flight Support Group); remainder of fiscal 2024 | HEICO anticipates net sales growth for the Flight Support Group during the remainder of fiscal 2024. | HEICO anticipates net sales growth for the Flight Support Group during the remainder of fiscal 2024. | reaffirmed | explicit |
| HEI 2024-05-28 | revenue_growth (Electronic Technologies Group); remainder of fiscal 2024 | HEICO anticipates net sales growth for the Electronic Technologies Group during the remainder of fiscal 2024. | HEICO anticipates net sales growth for the Electronic Technologies Group during the remainder of fiscal 2024. | reaffirmed | explicit |
| HEI 2024-05-28 | earnings_growth (Electronic Technologies Group); remainder of fiscal 2024 | HEICO forecasts strong earnings growth for the Electronic Technologies Group during the remainder of fiscal 2024. | HEICO forecasts strong earnings growth for the Electronic Technologies Group during the remainder of fiscal 2024. | unclear | unavailable |
| HEI 2025-08-25 | operating_cash_flow, GAAP; fiscal 2025 | HEICO forecasts strong operating cash flow for fiscal 2025. | HEICO forecasts strong operating cash flow for fiscal 2025. | reaffirmed | explicit |
| HEI 2025-08-25 | revenue_growth (Flight Support Group); unspecified future period | HEICO is confident of achieving net sales growth for the Flight Support Group during the remainder of fiscal 2025. | HEICO is confident of achieving net sales growth for the Flight Support Group. | unclear | unavailable |
| HEI 2025-08-25 | revenue_growth (Electronic Technologies Group); unspecified future period | HEICO is confident of achieving net sales growth for the Electronic Technologies Group during the remainder of fiscal 2025. | HEICO is confident of achieving net sales growth for the Electronic Technologies Group. | unclear | unavailable |
| HII 2025-05-01 | revenue (Shipbuilding), non-GAAP; fiscal 2025 | 8.9 to 9.1 billion USD | 8.9 to 9.1 billion USD | reaffirmed | explicit |
| HII 2025-05-01 | operating_margin (Shipbuilding), non-GAAP; fiscal 2025 | 5.5 to 6.5 percent | 5.5 to 6.5 percent | reaffirmed | explicit |
| HII 2025-05-01 | revenue (Mission Technologies); fiscal 2025 | 2.9 to 3.1 billion USD | 2.9 to 3.1 billion USD | reaffirmed | explicit |
| HII 2025-05-01 | operating_margin (Mission Technologies), non-GAAP; fiscal 2025 | 4 to 4.5 percent | 4 to 4.5 percent | reaffirmed | explicit |
| HII 2025-05-01 | ebitda_margin (Mission Technologies), non-GAAP; fiscal 2025 | 8 to 8.5 percent | 8 to 8.5 percent | reaffirmed | explicit |
| HII 2025-05-01 | operating_fas_cas_adjustment; fiscal 2025 | -43 million USD | -43 million USD | reaffirmed | explicit |
| HII 2025-05-01 | noncurrent_state_income_tax, non-GAAP; fiscal 2025 | ~0 million USD | ~0 million USD | reaffirmed | explicit |
| HII 2025-05-01 | interest_expense; fiscal 2025 | -130 million USD | -130 million USD | reaffirmed | explicit |
| HII 2025-05-01 | nonoperating_retirement_benefit; fiscal 2025 | 191 million USD | 191 million USD | reaffirmed | explicit |
| HII 2025-05-01 | effective_tax_rate; fiscal 2025 | ~21 percent | ~21 percent | reaffirmed | explicit |
| HII 2025-05-01 | depreciation_and_amortization; fiscal 2025 | ~340 million USD | ~340 million USD | reaffirmed | explicit |
| HII 2025-05-01 | capital_expenditures_percent_of_sales; fiscal 2025 | ~4 percent | ~4 percent | reaffirmed | explicit |
| HII 2025-05-01 | free_cash_flow, non-GAAP; fiscal 2025 | 300 to 500 million USD | 300 to 500 million USD | reaffirmed | explicit |
| HII 2025-05-01 | revenue_cagr; mid to long term (five to ten years) | >= 4 percent | >= 4 percent | unclear | calculated |
| HII 2025-05-01 | revenue_cagr (Shipbuilding), non-GAAP; mid to long term (five to ten years) | ~4 percent | ~4 percent | unclear | calculated |
| HII 2025-05-01 | revenue_cagr (Mission Technologies); mid to long term (five to ten years) | ~5 percent | ~5 percent | unclear | calculated |
| HII 2025-05-01 | revenue; fiscal 2030 | 15 billion USD | 15 billion USD | unclear | calculated |
| HII 2025-05-01 | contract_awards; fiscal 2025-2026 | >= 50 billion USD | >= 50 billion USD | unclear | calculated |
| HII 2025-05-01 | throughput_improvement (Shipbuilding); fiscal 2025 | 20 percent | 20 percent | unclear | calculated |
| HII 2025-05-01 | annualized_cost_savings; fiscal 2025 | 250 million USD | 250 million USD | unclear | calculated |
| HII 2026-02-05 | operating_fas_cas_adjustment; fiscal 2026 | -40 million USD | -44 million USD | lowered | calculated |
| HII 2026-02-05 | nonoperating_retirement_benefit; fiscal 2026 | 192 million USD | 213 million USD | raised | calculated |
| HII 2026-02-05 | revenue_cagr; medium term (next three to five years) | >= 4 percent | ~6 percent | unclear | unavailable |
| HII 2026-02-05 | revenue_cagr (Shipbuilding), non-GAAP; medium term (next three to five years) | ~4 percent | ~6 percent | unclear | unavailable |
| HII 2026-02-05 | revenue_cagr (Mission Technologies); medium term (next three to five years) | ~5 percent | ~5 percent | unclear | unavailable |
| HII 2026-02-05 | revenue; fiscal 2030 | 15 billion USD | >= 16 billion USD | unclear | unavailable |
| HII 2026-02-05 | cas_recoveries_over_cash_contributions; fiscal 2026 | -2 million USD | -4 million USD | lowered | calculated |
| HII 2026-02-05 | cas_recoveries_over_cash_contributions; fiscal 2027 | -1 million USD | -1 million USD | unclear | calculated |
| HII 2026-02-05 | cas_recoveries_over_cash_contributions; fiscal 2028 | -2 million USD | -3 million USD | lowered | calculated |
| HII 2026-02-05 | cas_recoveries_over_cash_contributions; fiscal 2029 | -4 million USD | -4 million USD | unclear | calculated |
| HII 2026-02-05 | fas_benefit; fiscal 2026 | 106 million USD | 123 million USD | raised | calculated |
| HII 2026-02-05 | fas_benefit; fiscal 2027 | 125 million USD | 127 million USD | raised | calculated |
| HII 2026-02-05 | fas_benefit; fiscal 2028 | 133 million USD | 134 million USD | raised | calculated |
| HII 2026-02-05 | fas_benefit; fiscal 2029 | 148 million USD | 138 million USD | lowered | calculated |
| HII 2026-02-05 | cas_expense; fiscal 2026 | 47 million USD | 46 million USD | lowered | calculated |
| HII 2026-02-05 | cas_expense; fiscal 2027 | 49 million USD | 48 million USD | lowered | calculated |
| HII 2026-02-05 | cas_expense; fiscal 2028 | 47 million USD | 44 million USD | lowered | calculated |
| HII 2026-02-05 | cas_expense; fiscal 2029 | 43 million USD | 40 million USD | lowered | calculated |
| HII 2026-02-05 | fas_cas_adjustment; fiscal 2026 | 153 million USD | 169 million USD | raised | calculated |
| HII 2026-02-05 | fas_cas_adjustment; fiscal 2027 | 174 million USD | 175 million USD | raised | calculated |
| HII 2026-02-05 | fas_cas_adjustment; fiscal 2028 | 180 million USD | 178 million USD | lowered | calculated |
| HII 2026-02-05 | fas_cas_adjustment; fiscal 2029 | 191 million USD | 179 million USD | lowered | calculated |
| HII 2026-02-05 | operating_fas_cas_adjustment; fiscal 2027 | -35 million USD | -39 million USD | lowered | calculated |
| HII 2026-02-05 | operating_fas_cas_adjustment; fiscal 2028 | -35 million USD | -41 million USD | lowered | calculated |
| HII 2026-02-05 | operating_fas_cas_adjustment; fiscal 2029 | -36 million USD | -42 million USD | lowered | calculated |
| HII 2026-02-05 | nonoperating_retirement_benefit; fiscal 2027 | 209 million USD | 214 million USD | raised | calculated |
| HII 2026-02-05 | nonoperating_retirement_benefit; fiscal 2028 | 215 million USD | 219 million USD | raised | calculated |
| HII 2026-02-05 | nonoperating_retirement_benefit; fiscal 2029 | 227 million USD | 220 million USD | lowered | calculated |
| HII 2026-02-05 | pension_and_postretirement_cash_contributions; fiscal 2026 | 49 million USD | 50 million USD | raised | calculated |
| HII 2026-02-05 | pension_and_postretirement_cash_contributions; fiscal 2027 | 50 million USD | 49 million USD | lowered | calculated |
| HII 2026-02-05 | pension_and_postretirement_cash_contributions; fiscal 2028 | 49 million USD | 47 million USD | lowered | calculated |
| HII 2026-02-05 | pension_and_postretirement_cash_contributions; fiscal 2029 | 47 million USD | 44 million USD | lowered | calculated |
| HII 2026-02-05 | pension_discount_rate; fiscal 2026 | 5.92 percent | 5.72 percent | lowered | calculated |
| HII 2026-02-05 | pension_discount_rate; fiscal 2027 | 5.98 percent | 5.72 percent | lowered | calculated |
| HII 2026-02-05 | pension_discount_rate; fiscal 2028 | 5.98 percent | 5.72 percent | lowered | calculated |
| HII 2026-02-05 | pension_discount_rate; fiscal 2029 | 5.98 percent | 5.72 percent | lowered | calculated |
| INTC 2024-10-31 | gross_capital_expenditures, GAAP; fiscal 2024 | ~25 to 27 billion USD | ~25 billion USD | lowered | calculated |
| INTC 2024-10-31 | gross_capital_expenditures, GAAP; fiscal 2025 | ~20 to 23 billion USD | ~20 to 23 billion USD | unclear | calculated |
| INTC 2024-10-31 | capital_related_government_incentives; fiscal 2024 | ~1.5 to 3.5 billion USD | ~1 billion USD | lowered | calculated |
| INTC 2024-10-31 | capital_related_government_incentives; fiscal 2025 | ~4 to 6 billion USD | ~4 to 6 billion USD | unclear | calculated |
| INTC 2024-10-31 | partner_contributions; fiscal 2024 | ~12.5 billion USD | ~13 billion USD | raised | calculated |
| INTC 2024-10-31 | partner_contributions; fiscal 2025 | ~4 to 5 billion USD | ~4 to 5 billion USD | unclear | calculated |
| INTC 2024-10-31 | net_capital_spending, non-GAAP; fiscal 2024 | ~11 to 13 billion USD | ~11 billion USD | lowered | calculated |
| INTC 2024-10-31 | net_capital_spending, non-GAAP; fiscal 2025 | ~12 to 14 billion USD | ~12 to 14 billion USD | unclear | calculated |
| INTC 2024-10-31 | rd_and_mga, GAAP; fiscal 2024 | ~22.9 billion USD | ~20 billion USD | lowered | calculated |
| INTC 2024-10-31 | rd_and_mga, non-GAAP; fiscal 2024 | ~20 billion USD | ~17.5 billion USD | lowered | calculated |
| INTC 2024-10-31 | cost_reductions; fiscal 2025 | > 10 billion USD | 10 billion USD | unclear | unavailable |
| INTC 2024-10-31 | tax_rate, non-GAAP; long term | 13 percent | 13 percent | unclear | calculated |
| INTC 2025-07-24 | gross_capital_expenditures, GAAP; fiscal 2025 | ~18 billion USD | ~18 billion USD | unclear | calculated |
| INTC 2025-07-24 | capital_related_government_incentives; fiscal 2025 | ~3 to 5 billion USD | ~3 to 5 billion USD | unclear | calculated |
| INTC 2025-07-24 | partner_contributions; fiscal 2025 | ~4 to 5 billion USD | ~4 to 5 billion USD | unclear | calculated |
| INTC 2025-07-24 | net_capital_spending, non-GAAP; fiscal 2025 | ~8 to 11 billion USD | ~8 to 11 billion USD | unclear | calculated |
| INTC 2025-07-24 | rd_and_mga, GAAP; fiscal 2025 | ~19.9 billion USD | ~22.1 billion USD | raised | calculated |
| INTC 2025-07-24 | rd_and_mga, GAAP; fiscal 2026 | ~19 billion USD | ~19 billion USD | unclear | calculated |
| INTC 2025-07-24 | rd_and_mga, non-GAAP; fiscal 2025 | ~17 billion USD | ~17 billion USD | reaffirmed | explicit |
| INTC 2025-07-24 | rd_and_mga, non-GAAP; fiscal 2026 | ~16 billion USD | ~16 billion USD | reaffirmed | explicit |
| INTC 2025-07-24 | core_workforce_reduction; end of fiscal 2025 | ~15 percent | 15 percent | unclear | calculated |
| INTC 2025-07-24 | tax_rate, non-GAAP; fiscal 2025 | 12 percent | 12 percent | unclear | calculated |
| LHX 2024-04-25 | revenue, GAAP; fiscal 2024 | 20.7 to 21.3 billion USD | 20.8 to 21.3 billion USD | unclear | unavailable |
| LHX 2024-04-25 | adjusted_segment_operating_margin, non-GAAP; fiscal 2024 | ~15 percent | > 15 percent | raised | explicit |
| LHX 2024-04-25 | diluted_eps, non-GAAP; fiscal 2024 | 12.4 to 12.8 per_share USD | 12.7 to 13.05 per_share USD | raised | explicit |
| LHX 2024-04-25 | adjusted_free_cash_flow, non-GAAP; fiscal 2024 | ~2.2 billion USD | ~2.2 billion USD | reaffirmed | explicit |
| LHX 2024-04-25 | revenue (Space & Airborne Systems), GAAP; fiscal 2024 | 6,900 to 7,100 million USD | ~7,000 million USD | unclear | unavailable |
| LHX 2024-04-25 | adjusted_segment_operating_margin (Space & Airborne Systems), non-GAAP; fiscal 2024 | Space & Airborne Systems 2024 operating margin expected to be mid-high 11%. | ~12 percent | unclear | unavailable |
| LHX 2024-04-25 | revenue (Integrated Mission Systems), GAAP; fiscal 2024 | 6,400 to 6,600 million USD | 6,400 to 6,600 million USD | unclear | calculated |
| LHX 2024-04-25 | adjusted_segment_operating_margin (Integrated Mission Systems), non-GAAP; fiscal 2024 | Integrated Mission Systems 2024 operating margin expected to be low-mid 11%. | Integrated Mission Systems 2024 operating margin expected to be low-mid 11%. | unclear | unavailable |
| LHX 2024-04-25 | revenue (Communication Systems), GAAP; fiscal 2024 | 5,300 to 5,400 million USD | 5,300 to 5,400 million USD | unclear | calculated |
| LHX 2024-04-25 | adjusted_segment_operating_margin (Communication Systems), non-GAAP; fiscal 2024 | Communication Systems 2024 operating margin expected to be low-mid 24%. | Communication Systems 2024 operating margin expected to be low-mid 24%. | unclear | unavailable |
| LHX 2024-04-25 | revenue (Aerojet Rocketdyne), GAAP; fiscal 2024 | 2,400 to 2,500 million USD | 2,400 to 2,500 million USD | unclear | calculated |
| LHX 2024-04-25 | adjusted_segment_operating_margin (Aerojet Rocketdyne), non-GAAP; fiscal 2024 | Aerojet Rocketdyne 2024 operating margin expected to be high 11%. | Aerojet Rocketdyne 2024 operating margin expected to be high 11%. | unclear | unavailable |
| LHX 2024-04-25 | fas_cas_operating_adjustment; fiscal 2024 | ~40 million USD | ~30 million USD | lowered | calculated |
| LHX 2024-04-25 | non_service_fas_pension_income, GAAP; fiscal 2024 | ~260 million USD | ~310 million USD | raised | calculated |
| LHX 2024-04-25 | net_interest_expense, GAAP; fiscal 2024 | ~650 million USD | ~650 million USD | unclear | calculated |
| LHX 2024-04-25 | tax_rate, non-GAAP; fiscal 2024 | 13 to 13.5 percent | 13 to 13.5 percent | unclear | calculated |
| LHX 2024-04-25 | average_diluted_shares_change; fiscal 2024 | Average diluted shares expected to be flat to up slightly. | Average diluted shares expected to be flat to up slightly. | unclear | unavailable |
| LHX 2024-04-25 | capital_expenditures_percent_of_sales; fiscal 2024 | ~2 percent | ~2 percent | unclear | calculated |
| LHX 2024-04-25 | lhx_next_implementation_costs; LHX NeXt program through 2025 | 400 million USD | 400 million USD | unclear | calculated |
| LHX 2024-04-25 | lhx_next_cost_savings; LHX NeXt program exiting year 3 | 1 billion USD | 1 billion USD | unclear | calculated |
| LHX 2024-04-25 | financial_framework; 2024-2026 | Management was confident of achieving the financial framework shared at investor day. | Management remains confident in the financial framework laid out at investor day. | unclear | unavailable |
| LHX 2024-10-24 | revenue, GAAP; fiscal 2024 | 21 to 21.3 billion USD | 21.1 to 21.3 billion USD | raised | explicit |
| LHX 2024-10-24 | adjusted_segment_operating_margin, non-GAAP; fiscal 2024 | 15.2 to 15.4 percent | ~15.5 percent | raised | explicit |
| LHX 2024-10-24 | diluted_eps, non-GAAP; fiscal 2024 | 12.85 to 13.15 per_share USD | 12.95 to 13.15 per_share USD | raised | explicit |
| LHX 2024-10-24 | adjusted_free_cash_flow, non-GAAP; fiscal 2024 | ~2.2 billion USD | ~2.2 billion USD | unclear | calculated |
| LHX 2024-10-24 | revenue (Space & Airborne Systems), GAAP; fiscal 2024 | ~7,000 million USD | ~7,000 million USD | unclear | calculated |
| LHX 2024-10-24 | adjusted_segment_operating_margin (Space & Airborne Systems), non-GAAP; fiscal 2024 | Space & Airborne Systems 2024 operating margin expected to be low 12%. | Space & Airborne Systems 2024 operating margin expected to be low 12%. | unclear | unavailable |
| LHX 2024-10-24 | revenue (Integrated Mission Systems), GAAP; fiscal 2024 | 6,500 to 6,700 million USD | 6,600 to 6,700 million USD | raised | calculated |
| LHX 2024-10-24 | adjusted_segment_operating_margin (Integrated Mission Systems), non-GAAP; fiscal 2024 | Integrated Mission Systems 2024 operating margin expected to be mid 11%. | Integrated Mission Systems 2024 operating margin expected to be mid - high 11%. | unclear | unavailable |
| LHX 2024-10-24 | revenue (Communication Systems), GAAP; fiscal 2024 | 5,300 to 5,400 million USD | ~5,400 million USD | raised | calculated |
| LHX 2024-10-24 | adjusted_segment_operating_margin (Communication Systems), non-GAAP; fiscal 2024 | Communication Systems 2024 operating margin expected to be mid 24%. | Communication Systems 2024 operating margin expected to be mid - high 24%. | unclear | unavailable |
| LHX 2024-10-24 | revenue (Aerojet Rocketdyne), GAAP; fiscal 2024 | 2,400 to 2,500 million USD | 2,400 to 2,500 million USD | unclear | calculated |
| LHX 2024-10-24 | adjusted_segment_operating_margin (Aerojet Rocketdyne), non-GAAP; fiscal 2024 | Aerojet Rocketdyne 2024 operating margin expected to be high 11%. | Aerojet Rocketdyne 2024 operating margin expected to be mid 12%. | unclear | unavailable |
| LHX 2024-10-24 | fas_cas_operating_adjustment; fiscal 2024 | ~30 million USD | ~30 million USD | unclear | calculated |
| LHX 2024-10-24 | non_service_fas_pension_income, GAAP; fiscal 2024 | ~310 million USD | ~310 million USD | unclear | calculated |
| LHX 2024-10-24 | net_interest_expense, GAAP; fiscal 2024 | ~660 million USD | ~660 million USD | unclear | calculated |
| LHX 2024-10-24 | tax_rate, non-GAAP; fiscal 2024 | 13 to 13.5 percent | 13 to 13.5 percent | unclear | calculated |
| LHX 2024-10-24 | average_diluted_shares_change; fiscal 2024 | Average diluted shares expected to remain flat. | Average diluted shares expected to remain flat. | unclear | unavailable |
| LHX 2024-10-24 | capital_expenditures_percent_of_sales; fiscal 2024 | ~2 percent | ~2 percent | unclear | calculated |
| LHX 2024-10-24 | lhx_next_cost_savings; fiscal 2024 | 400 million USD | >= 600 million USD | raised | explicit |
| LHX 2024-10-24 | lhx_next_cost_savings; LHX NeXt program long-term target | 1 billion USD | 1 billion USD | unclear | calculated |
| LHX 2024-10-24 | lhx_next_cost_savings_timing; LHX NeXt program long-term target | L3Harris expected gross run-rate savings of $1 billion exiting year 3. | L3Harris expects to reach its overall $1 billion LHX NeXt cost savings target a year early. | unclear | unavailable |
| LHX 2024-10-24 | lhx_next_implementation_costs; LHX NeXt program through 2025 | 400 million USD | LHX NeXt implementation costs are expected to continue through 2025. | unclear | unavailable |
| LMT 2024-04-23 | revenue, GAAP; fiscal 2024 | 68,500 to 70,000 million USD | 68,500 to 70,000 million USD | reaffirmed | explicit |
| LMT 2024-04-23 | business_segment_operating_profit, non-GAAP; fiscal 2024 | 7,175 to 7,375 million USD | 7,175 to 7,375 million USD | reaffirmed | explicit |
| LMT 2024-04-23 | total_fas_cas_pension_adjustment; fiscal 2024 | ~1,685 million USD | ~1,685 million USD | reaffirmed | explicit |
| LMT 2024-04-23 | diluted_eps, GAAP; fiscal 2024 | 25.65 to 26.35 per_share USD | 25.65 to 26.35 per_share USD | reaffirmed | explicit |
| LMT 2024-04-23 | operating_cash_flow, GAAP; fiscal 2024 | 7,750 to 8,050 million USD | 7,750 to 8,050 million USD | reaffirmed | explicit |
| LMT 2024-04-23 | capital_expenditures, GAAP; fiscal 2024 | ~1,750 million USD | ~1,750 million USD | reaffirmed | explicit |
| LMT 2024-04-23 | free_cash_flow, non-GAAP; fiscal 2024 | 6,000 to 6,300 million USD | 6,000 to 6,300 million USD | reaffirmed | explicit |
| LMT 2024-04-23 | fas_cas_operating_adjustment; fiscal 2024 | ~1,625 million USD | ~1,625 million USD | reaffirmed | explicit |
| LMT 2024-04-23 | intangible_asset_amortization; fiscal 2024 | ~245 million USD | ~245 million USD | reaffirmed | explicit |
| LMT 2024-04-23 | other_unallocated_items; fiscal 2024 | ~-400 million USD | ~-400 million USD | reaffirmed | explicit |
| LMT 2024-04-23 | operating_income, GAAP; fiscal 2024 | ~8,155 to 8,355 million USD | ~8,155 to 8,355 million USD | reaffirmed | explicit |
| LMT 2024-04-23 | cas_pension_cost; fiscal 2024 | ~1.7 billion USD | ~1.7 billion USD | reaffirmed | explicit |
| LMT 2024-04-23 | free_cash_flow_per_share_growth, non-GAAP; long term | Lockheed Martin targeted mid-single digit growth in free cash flow per share. | Lockheed Martin remains committed to meaningful long-term growth in free cash flow per share. | reaffirmed | explicit |
| LMT 2025-07-22 | revenue, GAAP; fiscal 2025 | ~73,750 to 74,750 million USD | ~73,750 to 74,750 million USD | reaffirmed | explicit |
| LMT 2025-07-22 | business_segment_operating_profit, non-GAAP; fiscal 2025 | ~8,100 to 8,200 million USD | ~6,600 to 6,700 million USD | lowered | calculated |
| LMT 2025-07-22 | total_fas_cas_pension_adjustment; fiscal 2025 | ~1,125 million USD | ~1,125 million USD | unclear | calculated |
| LMT 2025-07-22 | diluted_eps, GAAP; fiscal 2025 | ~27 to 27.3 per_share USD | ~21.7 to 22 per_share USD | lowered | calculated |
| LMT 2025-07-22 | operating_cash_flow, GAAP; fiscal 2025 | ~8,500 to 8,700 million USD | ~8,500 to 8,700 million USD | reaffirmed | explicit |
| LMT 2025-07-22 | capital_expenditures, GAAP; fiscal 2025 | ~1,900 million USD | ~1,900 million USD | reaffirmed | explicit |
| LMT 2025-07-22 | free_cash_flow, non-GAAP; fiscal 2025 | ~6,600 to 6,800 million USD | ~6,600 to 6,800 million USD | reaffirmed | explicit |
| LMT 2025-07-22 | fas_cas_operating_adjustment; fiscal 2025 | ~1,520 million USD | ~1,520 million USD | unclear | calculated |
| LMT 2025-07-22 | intangible_asset_amortization; fiscal 2025 | ~240 million USD | ~255 million USD | raised | calculated |
| LMT 2025-07-22 | other_unallocated_items; fiscal 2025 | ~-465 million USD | ~-335 million USD | raised | calculated |
| LMT 2025-07-22 | operating_income, GAAP; fiscal 2025 | ~8,915 to 9,015 million USD | ~7,530 to 7,630 million USD | lowered | calculated |
| LMT 2025-07-22 | cas_pension_cost; fiscal 2025 | 1,570 million USD | 1,570 million USD | unclear | calculated |
| LMT 2025-07-22 | fas_pension_expense_income, GAAP; fiscal 2025 | -445 million USD | -445 million USD | unclear | calculated |
| META 2025-04-30 | total_expenses, GAAP; fiscal 2025 | 114 to 119 billion USD | 113 to 118 billion USD | lowered | explicit |
| META 2025-04-30 | capital_expenditures, non-GAAP; fiscal 2025 | 60 to 65 billion USD | 64 to 72 billion USD | raised | explicit |
| META 2025-04-30 | tax_rate, GAAP; fiscal 2025 | 12 to 15 percent | 12 to 15 percent | unclear | calculated |
| META 2025-07-30 | total_expenses, GAAP; fiscal 2025 | 113 to 118 billion USD | 114 to 118 billion USD | raised | calculated |
| META 2025-07-30 | capital_expenditures, non-GAAP; fiscal 2025 | 64 to 72 billion USD | 66 to 72 billion USD | raised | calculated |
| META 2025-07-30 | tax_rate, GAAP; fiscal 2025 | 12 to 15 percent | Meta estimates that its 2025 tax rate will be higher than its second-quarter rate but cannot yet quantify the magnitude. | unclear | unavailable |
| META 2025-07-30 | regulatory_impact_on_revenue (Europe); from Q3 fiscal 2025 onward | Modifications to Meta's European advertising model could significantly affect its European business and revenue as early as the third quarter of 2025. | Further modifications sought by the European Commission could significantly and negatively affect Meta's European revenue as early as later in the third quarter of 2025. | unclear | unavailable |
| MPWR 2026-04-30 | tax_rate, non-GAAP; fiscal 2026 | 15 percent | 15 percent | unclear | calculated |
| MRVL 2025-05-06 | revenue; Q1 fiscal 2026 | 1.7812 to 1.9688 billion USD | ~1.8375 to 1.9125 billion USD | reaffirmed | explicit |
| MRVL 2026-05-27 | revenue_growth_trajectory; fiscal 2027 | Marvell expects year-over-year revenue growth to accelerate each quarter in fiscal 2027. | Marvell expects revenue growth to continue accelerating each quarter throughout fiscal 2027. | unclear | unavailable |
| MU 2025-06-25 | revenue; fiscal 2025 | Micron is on track for record revenue in fiscal 2025. | Micron is on track to deliver record revenue in fiscal 2025. | unclear | unavailable |
| MU 2025-06-25 | profitability; fiscal 2025 | Micron is on track for significantly improved profitability in fiscal 2025. | Micron is on track for solid profitability in fiscal 2025. | unclear | unavailable |
| NOC 2025-04-22 | revenue, GAAP; fiscal 2025 | 42,000 to 42,500 million USD | 42,000 to 42,500 million USD | reaffirmed | explicit |
| NOC 2025-04-22 | segment_operating_income, non-GAAP; fiscal 2025 | 4,650 to 4,800 million USD | 4,200 to 4,350 million USD | lowered | calculated |
| NOC 2025-04-22 | mtm_adjusted_eps, non-GAAP; fiscal 2025 | 27.85 to 28.25 per_share USD | 24.95 to 25.35 per_share USD | lowered | calculated |
| NOC 2025-04-22 | free_cash_flow, non-GAAP; fiscal 2025 | 2,850 to 3,250 million USD | 2,850 to 3,250 million USD | reaffirmed | explicit |
| NOC 2025-04-22 | revenue (Aeronautics Systems), GAAP; fiscal 2025 | 2025 Aeronautics Systems sales expected to be Low $13 billion. | 2025 Aeronautics Systems sales expected to be Low $13 billion. | unclear | unavailable |
| NOC 2025-04-22 | operating_margin (Aeronautics Systems), non-GAAP; fiscal 2025 | 2025 Aeronautics Systems operating margin rate expected to be Mid to High 9%. | 2025 Aeronautics Systems operating margin rate expected to be Low to Mid 6%. | unclear | unavailable |
| NOC 2025-04-22 | revenue (Defense Systems), GAAP; fiscal 2025 | 2025 Defense Systems sales expected to be Low $8 billion. | 2025 Defense Systems sales expected to be Low $8 billion. | unclear | unavailable |
| NOC 2025-04-22 | operating_margin (Defense Systems), non-GAAP; fiscal 2025 | 2025 Defense Systems operating margin rate expected to be Mid to High 9%. | 2025 Defense Systems operating margin rate expected to be Mid to High 9%. | unclear | unavailable |
| NOC 2025-04-22 | revenue (Mission Systems), GAAP; fiscal 2025 | ~12 billion USD | ~12 billion USD | unclear | calculated |
| NOC 2025-04-22 | operating_margin (Mission Systems), non-GAAP; fiscal 2025 | 2025 Mission Systems operating margin rate expected to be Mid 14%. | 2025 Mission Systems operating margin rate expected to be Mid 14%. | unclear | unavailable |
| NOC 2025-04-22 | revenue (Space Systems), GAAP; fiscal 2025 | ~11 billion USD | ~11 billion USD | unclear | calculated |
| NOC 2025-04-22 | operating_margin (Space Systems), non-GAAP; fiscal 2025 | 2025 Space Systems operating margin rate expected to be High 10%. | 2025 Space Systems operating margin rate expected to be High 10%. | unclear | unavailable |
| ORCL 2026-03-10 | revenue, GAAP; fiscal 2026 | 67 billion USD | 67 billion USD | reaffirmed | explicit |
| ORCL 2026-03-10 | capital_expenditures, GAAP; fiscal 2026 | 50 billion USD | 50 billion USD | reaffirmed | explicit |
| SMCI 2025-05-06 | revenue, GAAP; fiscal 2025 | 23.5 to 25 billion USD | 21.8 to 22.6 billion USD | lowered | calculated |
| SMCI 2026-05-05 | revenue, GAAP; fiscal 2026 | >= 40 billion USD | 38.9 to 40.4 billion USD | unclear | unavailable |
| TDG 2025-08-05 | revenue, GAAP; fiscal 2025 | 8,750 to 8,950 million USD | 8,760 to 8,820 million USD | lowered | explicit |
| TDG 2025-08-05 | net_income, GAAP; fiscal 2025 | 1,925 to 2,037 million USD | 1,932 to 1,980 million USD | unclear | unavailable |
| TDG 2025-08-05 | eps, GAAP; fiscal 2025 | 32.27 to 34.19 per_share USD | 32.39 to 33.21 per_share USD | unclear | unavailable |
| TDG 2025-08-05 | ebitda_as_defined, non-GAAP; fiscal 2025 | 4,615 to 4,755 million USD | 4,695 to 4,755 million USD | raised | explicit |
| TDG 2025-08-05 | adjusted_eps, non-GAAP; fiscal 2025 | 35.51 to 37.43 per_share USD | 36.33 to 37.15 per_share USD | raised | explicit |
| TDG 2025-08-05 | ebitda_as_defined_margin, non-GAAP; fiscal 2025 | ~52.9 percent | ~53.8 percent | raised | calculated |
| TDG 2025-08-05 | revenue_growth, GAAP; fiscal 2025 | 11.5 percent | 10.7 percent | lowered | calculated |
| TDG 2025-08-05 | net_income_growth, GAAP; fiscal 2025 | 15.5 percent | 14.1 percent | lowered | calculated |
| TDG 2025-08-05 | eps_growth, GAAP; fiscal 2025 | 29.7 percent | 28 percent | lowered | calculated |
| TDG 2025-08-05 | ebitda_as_defined_growth, non-GAAP; fiscal 2025 | 12.3 percent | 13.2 percent | raised | calculated |
| TDG 2025-08-05 | adjusted_eps_growth, non-GAAP; fiscal 2025 | 7.3 percent | 8.1 percent | raised | calculated |
| TDG 2025-08-05 | revenue_growth (Commercial OEM); fiscal 2025 | Fiscal 2025 Commercial OEM revenue growth in the low single-digit to mid single-digit percentage range. | Fiscal 2025 Commercial OEM revenue growth in the flat to low single-digit percentage range. | unclear | unavailable |
| TDG 2025-08-05 | revenue_growth (Commercial aftermarket); fiscal 2025 | Fiscal 2025 Commercial aftermarket revenue growth in the high single-digit to low double-digit percentage range; and. | Fiscal 2025 Commercial aftermarket revenue growth in the high single-digit to low double-digit percentage range; and. | reaffirmed | explicit |
| TDG 2025-08-05 | revenue_growth (Defense); fiscal 2025 | Fiscal 2025 Defense revenue growth in the high single-digit to low double-digit percentage range.. | Fiscal 2025 Defense revenue growth in the high single-digit to low double-digit percentage range.. | reaffirmed | explicit |
| TDG 2025-08-05 | depreciation_and_amortization, GAAP; fiscal 2025 | 380 million USD | 380 million USD | unclear | calculated |
| TDG 2025-08-05 | interest_expense_net, GAAP; fiscal 2025 | 1,540 million USD | 1,560 million USD | raised | calculated |
| TDG 2025-08-05 | income_tax_provision, GAAP; fiscal 2025 | 625 million USD | 618 million USD | lowered | calculated |
| TDG 2025-08-05 | ebitda, non-GAAP; fiscal 2025 | 4,526 million USD | 4,514 million USD | lowered | calculated |
| TDG 2025-08-05 | acquisition_transaction_and_integration_expenses, GAAP; fiscal 2025 | 30 million USD | 40 million USD | raised | calculated |
| TDG 2025-08-05 | stock_and_deferred_compensation_expense, GAAP; fiscal 2025 | 180 million USD | 180 million USD | unclear | calculated |
| TDG 2025-08-05 | other_ebitda_adjustments, non-GAAP; fiscal 2025 | -51 million USD | -16 million USD | raised | calculated |
| TDG 2025-08-05 | weighted_average_shares, GAAP; fiscal 2025 | 58,150,000 count | 58,175,000 count | raised | calculated |

## Qualitative extraction

The original schema had no dedicated fields for the ten qualitative categories. The proposed qualitative extraction was run on the five filings previously reviewed in full.

| Filing | Proposed qualitative facts |
| --- | ---: |
| BA 2024-10-11 | 14 |
| GOOGL 2026-02-04 | 15 |
| LHX 2024-10-24 | 22 |
| MRVL 2025-05-06 | 5 |
| SMCI 2026-05-05 | 13 |

| Category | Facts |
| --- | ---: |
| demand_acceleration_or_deterioration | 17 |
| customer_orders_and_cancellations | 1 |
| backlog_changes | 1 |
| pricing_and_competitive_pressure | 0 |
| operational_constraints | 5 |
| supply_chain_developments | 2 |
| capacity_and_utilization | 4 |
| management_outlook | 6 |
| material_risks | 13 |
| changes_in_business_conditions | 20 |

Numerical facts are copied unchanged from the original extraction. The number of qualitative facts is a coverage count; it does not establish precision or recall.
