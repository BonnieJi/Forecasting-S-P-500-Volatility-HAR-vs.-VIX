# Proposed Version 2 earnings filing extraction schema

This is a design proposal. The machine-readable definition is `extraction/schema_v2_proposal.json`, a JSON Schema draft 2020-12 document. It describes the structure of a future output and has not been implemented or used for extraction.

The design responds to `reports/five_filing_manual_completeness_audit.md`. That audit inventoried 210 material facts across Boeing, Alphabet, L3Harris, Marvell and Supermicro: 36 were fully captured, 25 partially captured and 149 missing. Of the omissions, 169 were schema limitations, four involved ambiguous instructions and one involved source ambiguity. The original prompt in `extraction/prompt.md` focuses on current-quarter, company-wide revenue, EPS and margins, plus company revenue and EPS guidance.

## 1. Proposed architecture

One JSON document represents one SEC filing. The layers are:

1. **Filing metadata.** Copied from SEC metadata and the filing itself. It records the accession, documents, fiscal reporting period, preliminary or final status, and separate timing fields.
2. **Extracted facts.** The LLM extracts only information stated in the filing into five collections: `financial_facts`, `guidance`, `unusual_items`, `developments`, and `risks_and_outlook`.
3. **Normalized facts.** A deterministic step converts units and standardizes period and scope names while retaining the original records.
4. **Calculated metrics.** A deterministic step applies a closed list of formulas to compatible inputs.
5. **Interpretations.** Optional qualitative assessments explain the business significance of referenced facts.
6. **Assessments and relationships.** Every record has a separate assessment containing extraction confidence and novelty. Relationships connect duplicates, components, causes, conflicts and later revisions.

The LLM would return the extracted layer. Deterministic processing would produce normalized facts and calculated metrics. Interpretation would be a separate optional step, so downstream models can select the layers they need. No layer contains BUY/SELL decisions, stock-return predictions or estimates of earnings surprises against analyst consensus.

Confidence is stored separately in `assessments` and linked to each fact through `subject_id`. This gives every financial fact a confidence value while keeping confidence and novelty out of the extracted content.

The original extraction remains the baseline. Future Version 2 outputs would be written to a separate directory.

## 2. Proposed JSON structure

```json
{
  "schema_version": "2.0-proposal",
  "filing": {
    "accession": "0000012927-24-000067",
    "cik": "12927",
    "ticker": "BA",
    "company": "The Boeing Company",
    "form": "8-K",
    "amendment_of": null,
    "sec_filing_date": "2024-10-11",
    "sec_acceptance_timestamp": "2024-10-11T20:39:18+00:00",
    "verified_public_availability_timestamp": null,
    "verified_public_availability_source": null,
    "public_availability_status": "unknown",
    "pipeline_first_seen_timestamp": null,
    "reporting_period": {
      "label": "third quarter of 2024",
      "type": "quarterly",
      "fiscal_year": 2024,
      "fiscal_quarter": 3,
      "start_date": null,
      "end_date": "2024-09-30"
    },
    "reporting_status": "preliminary",
    "reporting_status_evidence": [
      {
        "accession": "0000012927-24-000067",
        "document": "Exhibit 99.1",
        "section": null,
        "line": 54,
        "quote": "The preliminary estimated financial results for the quarter ended September 30, 2024 included in this press release are preliminary, unaudited and subject to completion, and may change as a result of management’s continued review.",
        "original_label": null,
        "table_context": null
      }
    ],
    "event_category": "preliminary_results",
    "documents": [
      {"document": "8-K", "name": "ba-20241011.htm", "sha256": null},
      {"document": "Exhibit 99.1", "name": "a202410oct118kexhibit991.htm", "sha256": null}
    ]
  },
  "extracted": {
    "financial_facts": [],
    "guidance": [],
    "unusual_items": [],
    "developments": [],
    "risks_and_outlook": []
  },
  "normalized_facts": [],
  "calculated_metrics": [],
  "interpretations": [],
  "assessments": [],
  "relationships": []
}
```

This illustration leaves document hashes null; a future implementation would populate them from the saved documents. Empty arrays mean that no qualifying item was extracted. Every property is required, unavailable information is represented by null, and additional properties are rejected.

A single audit item may map to several records. For example, Alphabet's full-year 2025 revenue of $402,836 million, up 15%, becomes a revenue fact and a revenue-growth fact. Conversely, L3Harris's current revenue guidance and its previous range, inventoried separately, belong to one guidance record.

### Financial facts and scope

`extracted.financial_facts` is a repeatable collection. It covers revenue, revenue growth, GAAP and non-GAAP EPS, net income, operating income, gross profit, operating and gross margins, EBITDA and adjusted EBITDA, operating and free cash flow, capital expenditure, cash and investments, debt, working capital, dividends, repurchases, and other material metrics. Metrics outside the canonical list use `other`, with the original label preserved.

Each fact carries its own scope. Scopes are named from the filing, so Boeing can use Commercial Airplanes, Alphabet can use Google Cloud and EMEA, and L3Harris can use Space & Airborne Systems. Corporate unallocated amounts and subsidiaries use `other`. A product sold in a specific geography uses one primary scope and `additional_dimensions`.

Extracted financial values retain the source's scale. Losses and cash outflows are negative. Expenses, capital expenditures, dividends and repurchases may be stored as positive magnitudes when the source presents them as spending amounts; `sign_convention` and `reported_text` preserve that distinction. Charges and gains are positive magnitudes, with `effect` identifying which one it is.

If a preliminary actual result is disclosed as a range, `value` is null and `range` stores the reported bounds. Any midpoint is a separate calculated metric.

### Guidance

Guidance can refer to any metric and any scope. Current and previous guidance each have their own amount, unit, currency and evidence. A bounded range uses `low` and `high`; a point uses `value`; a lower or upper bound uses the corresponding bound; qualitative guidance such as "low 12%" retains its wording. An explicitly stated midpoint goes in `reported_midpoint`. Calculated midpoints and bounds go in `calculated_metrics` and are linked through `calculated_value_ids`.

Preliminary estimates for a completed period are financial facts with `reporting_status` set to `preliminary`. Boeing's statement that it "expects to report" third-quarter revenue is therefore an actual preliminary result. Guidance describes a future period or a period that has not yet ended, including a full-year forecast issued during that year.

Direction rules:

- An explicit statement by the company establishes the direction, even when previous numerical guidance is unavailable.
- `newly_issued` requires the company to state that it is initiating or first issuing the guidance.
- `reaffirmed` requires an explicit reaffirmation or continuation.
- If the company says guidance was updated and the direction cannot be determined, use `updated_with_unknown_direction`.
- If no revision is stated and no comparable previous guidance exists, use `unknown`. This additional value preserves the distinction between an unstated change and an update of unknown direction.
- `not_applicable` is reserved for a forward-looking target for which the source makes clear that a revision comparison does not apply. The reason is recorded in `qualifiers`.
- Simultaneous changes use `direction` and `additional_directions`. Marvell reaffirmed its midpoint and narrowed its range.
- Direction describes numerical movement. Whether that movement is favorable belongs in `interpretations`.
- If an explicit statement conflicts with comparable numbers, retain the explicit statement, set the final direction to `unknown`, and flag the conflict for review.

### Risks and novelty

Material company-specific risks, management outlook, strategic changes and reporting-reliability statements go in `risks_and_outlook`. Their novelty is recorded in `assessments`.

- `new`: the disclosure is absent from the compared earlier filings, or the current filing explicitly identifies it as new.
- `updated`: the current disclosure changes a previously disclosed item.
- `repeated`: the same substantive disclosure appeared before.
- `resolved`: the company explicitly states that the issue has ended or been resolved.
- `no_longer_disclosed`: an earlier filing disclosed the item and the current comparable filing omits it. This record cites the earlier filing as evidence.
- `unknown`: there is insufficient evidence to determine novelty.

A risk that is no longer disclosed remains distinct from a resolved risk. Generic forward-looking-statement lists and standard risk-factor language are excluded. A specific disclosure embedded in a disclaimer, such as Supermicro's independent export-control review, is still extracted.

## 3. Field definitions and allowed values

The following tables list every named object in the proposal. Nested inline objects are shown in braces.

### `evidence`

| Field | Type or allowed values | Definition |
|---|---|---|
| `accession` | string | SEC accession of the document containing the quotation. |
| `document` | string | 8-K or exhibit identifier, such as Exhibit 99.1. |
| `section` | string or null | Item, heading or table name. |
| `line` | integer or null | One-based line in the saved text, if available. |
| `quote` | string | One contiguous verbatim quotation. |
| `original_label` | string or null | Original source label; null when the passage has no distinct label. |
| `table_context` | string or null | Headers identifying the selected column, period and units. |

### `provenance`

| Field | Type or allowed values | Definition |
|---|---|---|
| `extraction_type` | `explicit`, `derived` | Explicit disclosure or derived result. |
| `evidence` | array of `evidence` | One or more supporting quotations. |
| `calculation_formula` | string or null | Required for derived values; null for explicit values. |
| `input_refs` | array of string | IDs of input records. Nested components use a path such as `lhx_revenue_2024.current`. |

### `period`

| Field | Type or allowed values | Definition |
|---|---|---|
| `label` | string | Source wording for the period. |
| `type` | `quarterly`, `annual`, `half_year`, `year_to_date`, `trailing_twelve_months`, `instant`, `multi_year`, `run_rate`, `date_range`, `unspecified` | Type of period. |
| `fiscal_year` | integer or null | Fiscal year as designated by the company. |
| `fiscal_quarter` | `1`, `2`, `3`, `4`, null | Fiscal quarter, when applicable. |
| `start_date` | string or null | Start date only when established by the source. |
| `end_date` | string or null | End date or balance-sheet date only when established. |

### `scope`

| Field | Type or allowed values | Definition |
|---|---|---|
| `type` | `company`, `segment`, `product`, `program`, `geography`, `other` | Type of business scope. |
| `name` | string | Name disclosed by the company. |
| `parent_name` | string or null | Parent scope, when the filing establishes the hierarchy. |
| `additional_dimensions` | array of {type: `segment`, `product`, `program`, `geography`, `other`, name: string} | Other dimensions for an intersection, such as product and geography. |

### `comparison`

| Field | Type or allowed values | Definition |
|---|---|---|
| `type` | `year_over_year`, `quarter_over_quarter`, `sequential`, `versus_prior_balance`, `other` | Type of comparison. |
| `period` | `period` | Period to which the fact applies. |
| `comparative_fact_id` | string or null | Reference to the baseline financial fact. |

### `financial_fact`

| Field | Type or allowed values | Definition |
|---|---|---|
| `id` | string | Unique identifier within the filing output. |
| `metric` | `revenue`, `revenue_growth`, `revenue_change`, `revenue_run_rate`, `eps`, `eps_growth`, `eps_change`, `net_income`, `net_income_growth`, `operating_income`, `operating_income_growth`, `gross_profit`, `cost_of_revenue`, `operating_margin`, `gross_margin`, `margin_change`, `ebitda`, `adjusted_ebitda`, `ebitda_margin`, `operating_cash_flow`, `free_cash_flow`, `capital_expenditure`, `cash_and_equivalents`, `marketable_securities`, `cash_and_investments`, `debt`, `debt_issuance`, `debt_repayment`, `interest_expense`, `accounts_receivable`, `inventory`, `accounts_payable`, `working_capital`, `working_capital_cash_flow`, `dividend_per_share`, `dividends_paid`, `share_repurchases`, `investment`, `operating_expense`, `research_and_development`, `other_income`, `tax_rate`, `shares`, `orders`, `book_to_bill`, `backlog`, `operating_kpi`, `cost_savings`, `other`, `metric_growth`, `metric_change`, `current_assets`, `current_liabilities`, `repurchase_authorization`, `guidance_midpoint`, `guidance_low`, `guidance_high`, `guidance_width_change` | Canonical metric. Use `other` for a material metric outside the list and retain its original label. |
| `underlying_metric` | `revenue`, `revenue_growth`, `revenue_change`, `revenue_run_rate`, `eps`, `eps_growth`, `eps_change`, `net_income`, `net_income_growth`, `operating_income`, `operating_income_growth`, `gross_profit`, `cost_of_revenue`, `operating_margin`, `gross_margin`, `margin_change`, `ebitda`, `adjusted_ebitda`, `ebitda_margin`, `operating_cash_flow`, `free_cash_flow`, `capital_expenditure`, `cash_and_equivalents`, `marketable_securities`, `cash_and_investments`, `debt`, `debt_issuance`, `debt_repayment`, `interest_expense`, `accounts_receivable`, `inventory`, `accounts_payable`, `working_capital`, `working_capital_cash_flow`, `dividend_per_share`, `dividends_paid`, `share_repurchases`, `investment`, `operating_expense`, `research_and_development`, `other_income`, `tax_rate`, `shares`, `orders`, `book_to_bill`, `backlog`, `operating_kpi`, `cost_savings`, `other`, `metric_growth`, `metric_change`, `current_assets`, `current_liabilities`, `repurchase_authorization`, `guidance_midpoint`, `guidance_low`, `guidance_high`, `guidance_width_change` or null | Base metric for generic growth, changes or guidance calculations; otherwise null. |
| `original_metric_label` | string | Metric wording as printed, preserving distinctions such as pension-adjusted EPS. |
| `value` | number or null | Numeric value in the recorded unit. Null only for a reported actual range. |
| `range` | {low: number, high: number} or null | Reported low and high for an actual result disclosed as a range; otherwise null. |
| `reported_text` | string or null | Original printed expression, useful for parentheses, dashes and inequalities. |
| `qualifier` | `exact`, `approximate`, `greater_than`, `at_least`, `less_than`, `at_most`, `unknown` | Precision or inequality expressed by the source. |
| `sign_convention` | `signed`, `magnitude`, `not_applicable` | Whether the stored number is a signed result or a positive magnitude. |
| `unit` | `one`, `thousand`, `million`, `billion`, `percent`, `percentage_points`, `basis_points`, `per_share`, `shares`, `ratio`, `count`, `days`, `other` | Scale or measurement unit. |
| `unit_detail` | string or null | Additional unit information, such as percent of sales, tokens per minute or aircraft. |
| `currency` | `currency` | ISO 4217 currency code for monetary values; null for non-monetary values. |
| `period` | `period` | Period to which the fact applies. |
| `comparison` | `comparison` or null | Comparison type and baseline for a change or comparative observation; otherwise null. |
| `scope` | `scope` | Business entity or dimension named by the filing. |
| `accounting_basis` | `GAAP`, `non-GAAP`, `unknown` | Accounting basis supported by the label, statement or reconciliation. |
| `basis_detail` | string or null | Distinguishes organic, constant-currency, pension-adjusted and other variants. |
| `eps_type` | `basic`, `diluted`, `unknown`, `not_applicable` | Basic or diluted. Use unknown when EPS is disclosed without this distinction. |
| `reporting_status` | `preliminary`, `final`, `unknown` | Preliminary when the source says so; final only when explicitly identified as final. |
| `observation_role` | `current`, `comparative`, `calculation_input` | Current disclosure, comparative value, or supporting calculation input. |
| `value_origin` | `reported` | Reported in extracted facts; calculated in calculated metrics. |
| `qualifiers` | array of string | Additional source restrictions or explanations. |
| `provenance` | `explicit_provenance` | Evidence and extraction type. |

### `calculated_metric`

| Field | Type or allowed values | Definition |
|---|---|---|
| `id` | string | Unique identifier within the filing output. |
| `metric` | `revenue`, `revenue_growth`, `revenue_change`, `revenue_run_rate`, `eps`, `eps_growth`, `eps_change`, `net_income`, `net_income_growth`, `operating_income`, `operating_income_growth`, `gross_profit`, `cost_of_revenue`, `operating_margin`, `gross_margin`, `margin_change`, `ebitda`, `adjusted_ebitda`, `ebitda_margin`, `operating_cash_flow`, `free_cash_flow`, `capital_expenditure`, `cash_and_equivalents`, `marketable_securities`, `cash_and_investments`, `debt`, `debt_issuance`, `debt_repayment`, `interest_expense`, `accounts_receivable`, `inventory`, `accounts_payable`, `working_capital`, `working_capital_cash_flow`, `dividend_per_share`, `dividends_paid`, `share_repurchases`, `investment`, `operating_expense`, `research_and_development`, `other_income`, `tax_rate`, `shares`, `orders`, `book_to_bill`, `backlog`, `operating_kpi`, `cost_savings`, `other`, `metric_growth`, `metric_change`, `current_assets`, `current_liabilities`, `repurchase_authorization`, `guidance_midpoint`, `guidance_low`, `guidance_high`, `guidance_width_change` | Canonical metric. Use `other` for a material metric outside the list and retain its original label. |
| `underlying_metric` | `revenue`, `revenue_growth`, `revenue_change`, `revenue_run_rate`, `eps`, `eps_growth`, `eps_change`, `net_income`, `net_income_growth`, `operating_income`, `operating_income_growth`, `gross_profit`, `cost_of_revenue`, `operating_margin`, `gross_margin`, `margin_change`, `ebitda`, `adjusted_ebitda`, `ebitda_margin`, `operating_cash_flow`, `free_cash_flow`, `capital_expenditure`, `cash_and_equivalents`, `marketable_securities`, `cash_and_investments`, `debt`, `debt_issuance`, `debt_repayment`, `interest_expense`, `accounts_receivable`, `inventory`, `accounts_payable`, `working_capital`, `working_capital_cash_flow`, `dividend_per_share`, `dividends_paid`, `share_repurchases`, `investment`, `operating_expense`, `research_and_development`, `other_income`, `tax_rate`, `shares`, `orders`, `book_to_bill`, `backlog`, `operating_kpi`, `cost_savings`, `other`, `metric_growth`, `metric_change`, `current_assets`, `current_liabilities`, `repurchase_authorization`, `guidance_midpoint`, `guidance_low`, `guidance_high`, `guidance_width_change` or null | Base metric for generic growth, changes or guidance calculations; otherwise null. |
| `original_metric_label` | string | Metric wording as printed, preserving distinctions such as pension-adjusted EPS. |
| `value` | number | Numeric value in the recorded unit. Null only for a reported actual range. |
| `range` | {low: number, high: number} or null | Reported low and high for an actual result disclosed as a range; otherwise null. |
| `reported_text` | string or null | Original printed expression, useful for parentheses, dashes and inequalities. |
| `qualifier` | `exact`, `approximate`, `greater_than`, `at_least`, `less_than`, `at_most`, `unknown` | Precision or inequality expressed by the source. |
| `sign_convention` | `signed`, `magnitude`, `not_applicable` | Whether the stored number is a signed result or a positive magnitude. |
| `unit` | `one`, `thousand`, `million`, `billion`, `percent`, `percentage_points`, `basis_points`, `per_share`, `shares`, `ratio`, `count`, `days`, `other` | Scale or measurement unit. |
| `unit_detail` | string or null | Additional unit information, such as percent of sales, tokens per minute or aircraft. |
| `currency` | `currency` | ISO 4217 currency code for monetary values; null for non-monetary values. |
| `period` | `period` | Period to which the fact applies. |
| `comparison` | `comparison` or null | Comparison type and baseline for a change or comparative observation; otherwise null. |
| `scope` | `scope` | Business entity or dimension named by the filing. |
| `accounting_basis` | `GAAP`, `non-GAAP`, `unknown` | Accounting basis supported by the label, statement or reconciliation. |
| `basis_detail` | string or null | Distinguishes organic, constant-currency, pension-adjusted and other variants. |
| `eps_type` | `basic`, `diluted`, `unknown`, `not_applicable` | Basic or diluted. Use unknown when EPS is disclosed without this distinction. |
| `reporting_status` | `preliminary`, `final`, `unknown` | Preliminary when the source says so; final only when explicitly identified as final. |
| `observation_role` | `current`, `comparative`, `calculation_input` | Current disclosure, comparative value, or supporting calculation input. |
| `value_origin` | `calculated` | Reported in extracted facts; calculated in calculated metrics. |
| `qualifiers` | array of string | Additional source restrictions or explanations. |
| `provenance` | `derived_provenance` | Evidence and extraction type. |
| `reported_counterpart_id` | string or null | Reference to a reported value for the same measure, if one exists. |

### `amount`

| Field | Type or allowed values | Definition |
|---|---|---|
| `value` | number or null | Numeric value in the recorded unit. Null only for a reported actual range. |
| `low` | number or null | Lower numeric bound. |
| `high` | number or null | Upper numeric bound. |
| `form` | `point`, `range`, `lower_bound`, `upper_bound`, `qualitative`, `withdrawn`, `unknown` | SEC form. |
| `qualitative_text` | string or null | Original qualitative amount, such as `low 12%`. |
| `unit` | `one`, `thousand`, `million`, `billion`, `percent`, `percentage_points`, `basis_points`, `per_share`, `shares`, `ratio`, `count`, `days`, `other` or null | Scale or measurement unit. |
| `unit_detail` | string or null | Additional unit information, such as percent of sales, tokens per minute or aircraft. |
| `currency` | `currency` | ISO 4217 currency code for monetary values; null for non-monetary values. |
| `qualifier` | `exact`, `approximate`, `greater_than`, `at_least`, `less_than`, `at_most`, `unknown` | Precision or inequality expressed by the source. |
| `tolerance` | {value: number, unit: `percent`, `percentage_points`, `absolute`} or null | Disclosed plus-or-minus tolerance around a center value. |
| `provenance` | `explicit_provenance` | Evidence and extraction type. |

### `guidance`

| Field | Type or allowed values | Definition |
|---|---|---|
| `id` | string | Unique identifier within the filing output. |
| `metric` | `revenue`, `revenue_growth`, `revenue_change`, `revenue_run_rate`, `eps`, `eps_growth`, `eps_change`, `net_income`, `net_income_growth`, `operating_income`, `operating_income_growth`, `gross_profit`, `cost_of_revenue`, `operating_margin`, `gross_margin`, `margin_change`, `ebitda`, `adjusted_ebitda`, `ebitda_margin`, `operating_cash_flow`, `free_cash_flow`, `capital_expenditure`, `cash_and_equivalents`, `marketable_securities`, `cash_and_investments`, `debt`, `debt_issuance`, `debt_repayment`, `interest_expense`, `accounts_receivable`, `inventory`, `accounts_payable`, `working_capital`, `working_capital_cash_flow`, `dividend_per_share`, `dividends_paid`, `share_repurchases`, `investment`, `operating_expense`, `research_and_development`, `other_income`, `tax_rate`, `shares`, `orders`, `book_to_bill`, `backlog`, `operating_kpi`, `cost_savings`, `other`, `metric_growth`, `metric_change`, `current_assets`, `current_liabilities`, `repurchase_authorization`, `guidance_midpoint`, `guidance_low`, `guidance_high`, `guidance_width_change` | Canonical metric. Use `other` for a material metric outside the list and retain its original label. |
| `original_metric_label` | string | Metric wording as printed, preserving distinctions such as pension-adjusted EPS. |
| `period` | `period` | Period to which the fact applies. |
| `scope` | `scope` | Business entity or dimension named by the filing. |
| `accounting_basis` | `GAAP`, `non-GAAP`, `unknown` | Accounting basis supported by the label, statement or reconciliation. |
| `basis_detail` | string or null | Distinguishes organic, constant-currency, pension-adjusted and other variants. |
| `eps_type` | `basic`, `diluted`, `unknown`, `not_applicable` | Basic or diluted. Use unknown when EPS is disclosed without this distinction. |
| `current` | `amount` | Current guidance as disclosed. |
| `previous` | `amount` or null | Previous comparable guidance; null if unavailable. |
| `reported_midpoint` | `amount` or null | Midpoint explicitly stated by the company; otherwise null. |
| `calculated_value_ids` | array of string | References to calculated midpoints and bounds. |
| `comparability` | `comparable`, `not_comparable`, `unknown` | Whether current and previous guidance describe the same measure. |
| `explicit_revision_status` | `raised`, `lowered`, `reaffirmed`, `narrowed`, `widened`, `withdrawn`, `initiated`, `updated`, `none_stated` | Revision wording stated by the company. |
| `explicit_revision_evidence` | array of `evidence` | Evidence for the company's revision statement. |
| `direction` | `raised`, `lowered`, `reaffirmed`, `narrowed`, `widened`, `withdrawn`, `newly_issued`, `updated_with_unknown_direction`, `not_applicable`, `unknown` | Direction of the change. |
| `additional_directions` | array of `raised`, `lowered`, `reaffirmed`, `narrowed`, `widened`, `withdrawn`, `newly_issued`, `updated_with_unknown_direction`, `not_applicable`, `unknown` | Further simultaneous changes, such as a reaffirmed midpoint with a narrowed range. |
| `direction_basis` | `explicit`, `calculated`, `unavailable` | Source of the direction classification. |
| `direction_provenance` | `provenance` or null | Evidence or calculation supporting the direction. |
| `assumptions` | array of {description: string, amount: `amount` or null, provenance: `explicit_provenance`} | Disclosed assumptions, each with its own evidence. |
| `qualifiers` | array of string | Additional source restrictions or explanations. |
| `provenance` | `explicit_provenance` | Evidence and extraction type. |

### `unusual_item`

| Field | Type or allowed values | Definition |
|---|---|---|
| `id` | string | Unique identifier within the filing output. |
| `original_label` | string | Original name of the charge or gain. |
| `effect` | `charge`, `gain`, `mixed` | Charge, gain or mixed item. |
| `type` | `restructuring`, `impairment`, `contract_loss`, `litigation`, `acquisition_related`, `divestiture`, `program`, `compensation`, `inventory_write_down`, `investment_gain_loss`, `other` | Type of charge or gain. |
| `amount` | `amount` | Amount and its evidence. |
| `cause` | string or null | Cause stated by the company; null if undisclosed. |
| `period` | `period` | Period to which the fact applies. |
| `tax_basis` | `pre_tax`, `after_tax`, `tax_effect`, `unknown` | Pre-tax, after-tax, tax effect or unknown. |
| `scope` | `scope` | Business entity or dimension named by the filing. |
| `reporting_status` | `preliminary`, `final`, `unknown` | Preliminary when the source says so; final only when explicitly identified as final. |
| `hierarchy_role` | `total`, `subtotal`, `component`, `standalone` | Position in a total and component hierarchy. |
| `parent_id` | string or null | Immediate parent unusual item. |
| `breakdown_completeness` | `complete`, `partial`, `none`, `unknown` | Whether the disclosed components account for the entire parent. |
| `related_financial_fact_ids` | array of string | Financial results that include this item. |
| `impacts` | array of {metric: `revenue`, `revenue_growth`, `revenue_change`, `revenue_run_rate`, `eps`, `eps_growth`, `eps_change`, `net_income`, `net_income_growth`, `operating_income`, `operating_income_growth`, `gross_profit`, `cost_of_revenue`, `operating_margin`, `gross_margin`, `margin_change`, `ebitda`, `adjusted_ebitda`, `ebitda_margin`, `operating_cash_flow`, `free_cash_flow`, `capital_expenditure`, `cash_and_equivalents`, `marketable_securities`, `cash_and_investments`, `debt`, `debt_issuance`, `debt_repayment`, `interest_expense`, `accounts_receivable`, `inventory`, `accounts_payable`, `working_capital`, `working_capital_cash_flow`, `dividend_per_share`, `dividends_paid`, `share_repurchases`, `investment`, `operating_expense`, `research_and_development`, `other_income`, `tax_rate`, `shares`, `orders`, `book_to_bill`, `backlog`, `operating_kpi`, `cost_savings`, `other`, `metric_growth`, `metric_change`, `current_assets`, `current_liabilities`, `repurchase_authorization`, `guidance_midpoint`, `guidance_low`, `guidance_high`, `guidance_width_change`, original_label: string, value: number, unit: `one`, `thousand`, `million`, `billion`, `percent`, `percentage_points`, `basis_points`, `per_share`, `shares`, `ratio`, `count`, `days`, `other`, currency: `currency`, tax_basis: `pre_tax`, `after_tax`, `tax_effect`, `unknown`, eps_type: `basic`, `diluted`, `unknown`, `not_applicable`, provenance: `explicit_provenance`} | Disclosed effects on tax, net income or EPS. |
| `provenance` | `explicit_provenance` | Evidence and extraction type. |

### `development`

| Field | Type or allowed values | Definition |
|---|---|---|
| `id` | string | Unique identifier within the filing output. |
| `category` | `orders`, `book_to_bill`, `backlog`, `cancellation`, `demand_change`, `customer_win`, `customer_loss`, `production_change`, `delivery_delay`, `certification_delay`, `capacity_constraint`, `capacity_expansion`, `labor_disruption`, `supply_chain`, `product_launch`, `product_discontinuation`, `acquisition`, `divestiture`, `pricing`, `financing`, `segment_performance`, `cost_savings`, `other` | Development category. |
| `description` | string | Concise description faithful to the source. |
| `scope` | `scope` | Business entity or dimension named by the filing. |
| `period` | `period` | Period to which the fact applies. |
| `direction` | `increase`, `decrease`, `mixed`, `unchanged`, `started`, `ended`, `delayed`, `unclear`, `not_applicable` | Direction of the change. |
| `event_status` | `occurred`, `ongoing`, `planned`, `anticipated`, `completed`, `pending`, `cancelled`, `unknown` | Whether the development occurred, is ongoing, planned or pending. |
| `related_ids` | array of string | Linked records. |
| `provenance` | `explicit_provenance` | Evidence and extraction type. |

### `risk_outlook`

| Field | Type or allowed values | Definition |
|---|---|---|
| `id` | string | Unique identifier within the filing output. |
| `kind` | `risk`, `management_outlook`, `strategic_change`, `reporting_reliability` | Risk, management outlook, strategic change or reporting reliability. |
| `statement` | string | Concise statement or interpretation. |
| `scope` | `scope` | Business entity or dimension named by the filing. |
| `period` | `period` | Period to which the fact applies. |
| `related_ids` | array of string | Linked records. |
| `provenance` | `explicit_provenance` | Evidence and extraction type. |

### `normalized_fact`

| Field | Type or allowed values | Definition |
|---|---|---|
| `id` | string | Unique identifier within the filing output. |
| `source_id` | string | Record being normalized. |
| `source_component` | `value`, `current_low`, `current_high`, `current_value`, `previous_low`, `previous_high`, `previous_value`, `amount` | Specific numeric component being normalized. |
| `metric` | `revenue`, `revenue_growth`, `revenue_change`, `revenue_run_rate`, `eps`, `eps_growth`, `eps_change`, `net_income`, `net_income_growth`, `operating_income`, `operating_income_growth`, `gross_profit`, `cost_of_revenue`, `operating_margin`, `gross_margin`, `margin_change`, `ebitda`, `adjusted_ebitda`, `ebitda_margin`, `operating_cash_flow`, `free_cash_flow`, `capital_expenditure`, `cash_and_equivalents`, `marketable_securities`, `cash_and_investments`, `debt`, `debt_issuance`, `debt_repayment`, `interest_expense`, `accounts_receivable`, `inventory`, `accounts_payable`, `working_capital`, `working_capital_cash_flow`, `dividend_per_share`, `dividends_paid`, `share_repurchases`, `investment`, `operating_expense`, `research_and_development`, `other_income`, `tax_rate`, `shares`, `orders`, `book_to_bill`, `backlog`, `operating_kpi`, `cost_savings`, `other`, `metric_growth`, `metric_change`, `current_assets`, `current_liabilities`, `repurchase_authorization`, `guidance_midpoint`, `guidance_low`, `guidance_high`, `guidance_width_change` | Canonical metric. Use `other` for a material metric outside the list and retain its original label. |
| `value` | number | Numeric value in the recorded unit. Null only for a reported actual range. |
| `unit` | `currency_units`, `percent`, `percentage_points`, `per_share`, `shares`, `ratio`, `count`, `days`, `other` | Scale or measurement unit. |
| `currency` | `currency` | ISO 4217 currency code for monetary values; null for non-monetary values. |
| `period` | `period` | Period to which the fact applies. |
| `scope` | `scope` | Business entity or dimension named by the filing. |
| `accounting_basis` | `GAAP`, `non-GAAP`, `unknown` | Accounting basis supported by the label, statement or reconciliation. |
| `basis_detail` | string or null | Distinguishes organic, constant-currency, pension-adjusted and other variants. |
| `rules` | array of string | Normalization operations applied. |
| `provenance` | `derived_provenance` | Evidence and extraction type. |

### `interpretation`

| Field | Type or allowed values | Definition |
|---|---|---|
| `id` | string | Unique identifier within the filing output. |
| `subject_ids` | array of string | Records supporting the interpretation. |
| `statement` | string | Concise statement or interpretation. |
| `business_implication` | `positive`, `negative`, `mixed`, `unclear`, `not_applicable` | Qualitative business assessment, separate from extracted facts. |
| `rationale` | string | Explanation. |
| `provenance` | {extraction_type: `derived`, evidence: array of `evidence`, calculation_formula: string or null, input_refs: array of string} | Evidence and extraction type. |

### `assessment`

| Field | Type or allowed values | Definition |
|---|---|---|
| `subject_id` | string | Assessed record. |
| `confidence` | {level: `high`, `medium`, `low`, rationale: string} | Confidence that the extraction matches the source. |
| `novelty` | {status: `new`, `updated`, `repeated`, `resolved`, `no_longer_disclosed`, `unknown`, compared_accessions: array of string, previous_evidence: array of `evidence`, rationale: string} | Disclosure history of the fact. |

### `relationship`

| Field | Type or allowed values | Definition |
|---|---|---|
| `from_id` | string | Starting record. |
| `to_id` | string | Target record. |
| `type` | `duplicate_of`, `rounded_version_of`, `component_of`, `included_in_financial_result`, `causes`, `related_to`, `conflicts_with`, `supersedes` | Relationship from `from_id` to `to_id`. |
| `rationale` | string | Explanation. |

### `filing`

| Field | Type or allowed values | Definition |
|---|---|---|
| `accession` | string | SEC accession of the document containing the quotation. |
| `cik` | string | SEC central index key. |
| `ticker` | string | Trading symbol. |
| `company` | string | Registrant name. |
| `form` | string | SEC form. |
| `amendment_of` | string or null | Accession amended by this filing, if established. |
| `sec_filing_date` | string | Date recorded by the SEC as the filing date. |
| `sec_acceptance_timestamp` | string or null | SEC acceptance time with time zone. |
| `verified_public_availability_timestamp` | string or null | Independently verified publication time; null if unavailable. |
| `verified_public_availability_source` | string or null | Evidence identifying the verified publication. |
| `public_availability_status` | `verified`, `unknown` | Whether public availability has been verified. |
| `pipeline_first_seen_timestamp` | string or null | Time the local pipeline first observed the filing. |
| `reporting_period` | `period` or null | Fiscal reporting period; null for a filing without a historical reporting period. |
| `reporting_status` | `preliminary`, `final`, `mixed`, `unknown`, `not_applicable` | Preliminary when the source says so; final only when explicitly identified as final. |
| `reporting_status_evidence` | array of `evidence` | Evidence for the filing-level reporting status. |
| `event_category` | `earnings_release`, `preliminary_results`, `guidance_update`, `other` | Type of earnings-related filing. |
| `documents` | array of {document: string, name: string, sha256: string or null} | Documents included in the filing and their hashes. |

### Temporal and availability rules

SEC filing date, SEC acceptance timestamp, verified public availability timestamp and pipeline first-seen timestamp are separate fields. All timestamps include a time zone. A verified public availability timestamp requires a source, such as a timestamped SEC dissemination record, issuer publication or newswire publication. SEC acceptance alone leaves verified public availability unknown.

In the saved timestamp data, all five audited filings have SEC acceptance timestamps and unknown verified public availability. A later verification would be appended as new metadata without changing the original filing record.

Reporting status is stored both for the filing and for each fact. An ordinary unaudited quarterly release is not automatically preliminary, and it is marked `final` only if the source identifies it as final. If a filing mixes preliminary and final information, the filing status is `mixed`. A later final result links to the earlier preliminary result with `supersedes`; both versions remain available for point-in-time analysis.

## 4. Examples from all five companies

These are manually constructed illustrations of selected records. They are fragments, so each shows only the collections relevant to the example. A complete output would also include an assessment for every record.

### Boeing

```json
{
  "extracted": {
    "financial_facts": [
      {
        "id": "ba_eps",
        "metric": "eps",
        "underlying_metric": null,
        "original_metric_label": "GAAP loss per share",
        "value": -9.97,
        "range": null,
        "reported_text": "($9.97)",
        "qualifier": "exact",
        "sign_convention": "signed",
        "unit": "per_share",
        "unit_detail": null,
        "currency": "USD",
        "period": {
          "label": "third quarter of 2024",
          "type": "quarterly",
          "fiscal_year": 2024,
          "fiscal_quarter": 3,
          "start_date": null,
          "end_date": "2024-09-30"
        },
        "comparison": null,
        "scope": {"type": "company", "name": "The Boeing Company", "parent_name": null, "additional_dimensions": []},
        "accounting_basis": "GAAP",
        "basis_detail": null,
        "eps_type": "unknown",
        "reporting_status": "preliminary",
        "observation_role": "current",
        "value_origin": "reported",
        "qualifiers": [],
        "provenance": {
          "extraction_type": "explicit",
          "evidence": [
            {
              "accession": "0000012927-24-000067",
              "document": "Exhibit 99.1",
              "section": null,
              "line": 49,
              "quote": "GAAP loss per share of ($9.97)",
              "original_label": "GAAP loss per share",
              "table_context": null
            },
            {
              "accession": "0000012927-24-000067",
              "document": "Exhibit 99.1",
              "section": null,
              "line": 54,
              "quote": "The preliminary estimated financial results for the quarter ended September 30, 2024 included in this press release are preliminary, unaudited and subject to completion, and may change as a result of management’s continued review.",
              "original_label": null,
              "table_context": null
            }
          ],
          "calculation_formula": null,
          "input_refs": []
        }
      }
    ],
    "unusual_items": [
      {
        "id": "ba_bca_charge",
        "original_label": "pre-tax earnings charges",
        "effect": "charge",
        "type": "program",
        "amount": {
          "value": 3.0,
          "low": null,
          "high": null,
          "form": "point",
          "qualitative_text": null,
          "unit": "billion",
          "unit_detail": null,
          "currency": "USD",
          "qualifier": "exact",
          "tolerance": null,
          "provenance": {
            "extraction_type": "explicit",
            "evidence": [
              {
                "accession": "0000012927-24-000067",
                "document": "Exhibit 99.1",
                "section": null,
                "line": 51,
                "quote": "Commercial Airplanes expects to recognize pre-tax earnings charges of $3.0 billion on the 777X and 767 programs.",
                "original_label": "pre-tax earnings charges",
                "table_context": null
              }
            ],
            "calculation_formula": null,
            "input_refs": []
          }
        },
        "cause": null,
        "period": {
          "label": "third quarter of 2024",
          "type": "quarterly",
          "fiscal_year": 2024,
          "fiscal_quarter": 3,
          "start_date": null,
          "end_date": "2024-09-30"
        },
        "tax_basis": "pre_tax",
        "scope": {"type": "segment", "name": "Commercial Airplanes", "parent_name": "The Boeing Company", "additional_dimensions": []},
        "reporting_status": "preliminary",
        "hierarchy_role": "total",
        "parent_id": null,
        "breakdown_completeness": "complete",
        "impacts": [],
        "related_financial_fact_ids": [],
        "provenance": {
          "extraction_type": "explicit",
          "evidence": [
            {
              "accession": "0000012927-24-000067",
              "document": "Exhibit 99.1",
              "section": null,
              "line": 51,
              "quote": "Commercial Airplanes expects to recognize pre-tax earnings charges of $3.0 billion on the 777X and 767 programs.",
              "original_label": "pre-tax earnings charges",
              "table_context": null
            }
          ],
          "calculation_formula": null,
          "input_refs": []
        }
      },
      {
        "id": "ba_777_charge",
        "original_label": "pre-tax earnings charge",
        "effect": "charge",
        "type": "program",
        "amount": {
          "value": 2.6,
          "low": null,
          "high": null,
          "form": "point",
          "qualitative_text": null,
          "unit": "billion",
          "unit_detail": null,
          "currency": "USD",
          "qualifier": "exact",
          "tolerance": null,
          "provenance": {
            "extraction_type": "explicit",
            "evidence": [
              {
                "accession": "0000012927-24-000067",
                "document": "Exhibit 99.1",
                "section": null,
                "line": 51,
                "quote": "The company now anticipates first delivery of the 777-9 in 2026 and the 777-8 freighter in 2028, resulting in a pre-tax earnings charge of $2.6 billion.",
                "original_label": "pre-tax earnings charge",
                "table_context": null
              }
            ],
            "calculation_formula": null,
            "input_refs": []
          }
        },
        "cause": "Revised first-delivery schedule for the 777-9 and 777-8 freighter",
        "period": {
          "label": "third quarter of 2024",
          "type": "quarterly",
          "fiscal_year": 2024,
          "fiscal_quarter": 3,
          "start_date": null,
          "end_date": "2024-09-30"
        },
        "tax_basis": "pre_tax",
        "scope": {"type": "program", "name": "777X", "parent_name": "Commercial Airplanes", "additional_dimensions": []},
        "reporting_status": "preliminary",
        "hierarchy_role": "component",
        "parent_id": "ba_bca_charge",
        "breakdown_completeness": "none",
        "impacts": [],
        "related_financial_fact_ids": [],
        "provenance": {
          "extraction_type": "explicit",
          "evidence": [
            {
              "accession": "0000012927-24-000067",
              "document": "Exhibit 99.1",
              "section": null,
              "line": 51,
              "quote": "The company now anticipates first delivery of the 777-9 in 2026 and the 777-8 freighter in 2028, resulting in a pre-tax earnings charge of $2.6 billion.",
              "original_label": "pre-tax earnings charge",
              "table_context": null
            }
          ],
          "calculation_formula": null,
          "input_refs": []
        }
      },
      {
        "id": "ba_767_charge",
        "original_label": "pre-tax charge",
        "effect": "charge",
        "type": "program",
        "amount": {
          "value": 0.4,
          "low": null,
          "high": null,
          "form": "point",
          "qualitative_text": null,
          "unit": "billion",
          "unit_detail": null,
          "currency": "USD",
          "qualifier": "exact",
          "tolerance": null,
          "provenance": {
            "extraction_type": "explicit",
            "evidence": [
              {
                "accession": "0000012927-24-000067",
                "document": "Exhibit 99.1",
                "section": null,
                "line": 51,
                "quote": "Commercial Airplanes also plans to conclude production of the 767 freighter and recognize a $0.4 billion pre-tax charge on the program, which also reflects impacts from the IAM work stoppage.",
                "original_label": "pre-tax charge",
                "table_context": null
              }
            ],
            "calculation_formula": null,
            "input_refs": []
          }
        },
        "cause": "Plan to conclude production of the 767 freighter and impacts from the IAM work stoppage",
        "period": {
          "label": "third quarter of 2024",
          "type": "quarterly",
          "fiscal_year": 2024,
          "fiscal_quarter": 3,
          "start_date": null,
          "end_date": "2024-09-30"
        },
        "tax_basis": "pre_tax",
        "scope": {"type": "program", "name": "767", "parent_name": "Commercial Airplanes", "additional_dimensions": []},
        "reporting_status": "preliminary",
        "hierarchy_role": "component",
        "parent_id": "ba_bca_charge",
        "breakdown_completeness": "none",
        "impacts": [],
        "related_financial_fact_ids": [],
        "provenance": {
          "extraction_type": "explicit",
          "evidence": [
            {
              "accession": "0000012927-24-000067",
              "document": "Exhibit 99.1",
              "section": null,
              "line": 51,
              "quote": "Commercial Airplanes also plans to conclude production of the 767 freighter and recognize a $0.4 billion pre-tax charge on the program, which also reflects impacts from the IAM work stoppage.",
              "original_label": "pre-tax charge",
              "table_context": null
            }
          ],
          "calculation_formula": null,
          "input_refs": []
        }
      }
    ],
    "developments": [
      {
        "id": "ba_777_delivery",
        "category": "delivery_delay",
        "description": "Boeing now anticipates first delivery of the 777-9 in 2026.",
        "scope": {"type": "program", "name": "777-9", "parent_name": "Commercial Airplanes", "additional_dimensions": []},
        "period": {"label": "2026", "type": "annual", "fiscal_year": 2026, "fiscal_quarter": null, "start_date": null, "end_date": null},
        "direction": "delayed",
        "event_status": "anticipated",
        "related_ids": ["ba_777_charge"],
        "provenance": {
          "extraction_type": "explicit",
          "evidence": [
            {
              "accession": "0000012927-24-000067",
              "document": "Exhibit 99.1",
              "section": null,
              "line": 51,
              "quote": "The company now anticipates first delivery of the 777-9 in 2026",
              "original_label": null,
              "table_context": null
            }
          ],
          "calculation_formula": null,
          "input_refs": []
        }
      }
    ]
  },
  "assessments": [
    {
      "subject_id": "ba_eps",
      "confidence": {"level": "medium", "rationale": "The loss is explicit; Boeing does not specify whether the EPS is basic or diluted."},
      "novelty": {
        "status": "unknown",
        "compared_accessions": [],
        "previous_evidence": [],
        "rationale": "No earlier filing was compared for this illustrative example."
      }
    }
  ]
}
```

### Alphabet

```json
{
  "extracted": {
    "financial_facts": [
      {
        "id": "googl_rev",
        "metric": "revenue",
        "underlying_metric": null,
        "original_metric_label": "Revenues",
        "value": 113828,
        "range": null,
        "reported_text": null,
        "qualifier": "exact",
        "sign_convention": "signed",
        "unit": "million",
        "unit_detail": null,
        "currency": "USD",
        "period": {"label": "Q4 2025", "type": "quarterly", "fiscal_year": 2025, "fiscal_quarter": 4, "start_date": null, "end_date": "2025-12-31"},
        "comparison": null,
        "scope": {"type": "company", "name": "Alphabet Inc.", "parent_name": null, "additional_dimensions": []},
        "accounting_basis": "GAAP",
        "basis_detail": null,
        "eps_type": "not_applicable",
        "reporting_status": "unknown",
        "observation_role": "current",
        "value_origin": "reported",
        "qualifiers": [],
        "provenance": {
          "extraction_type": "explicit",
          "evidence": [
            {
              "accession": "0001652044-26-000012",
              "document": "Exhibit 99.1",
              "section": "CONSOLIDATED STATEMENTS OF INCOME",
              "line": 195,
              "quote": "Revenues | $96,469 | $113,828 | $350,018 | $402,836",
              "original_label": "Revenues",
              "table_context": "CONSOLIDATED STATEMENTS OF INCOME; quarter ended December 31, 2024 and 2025 are the first two numeric columns; in millions."
            }
          ],
          "calculation_formula": null,
          "input_refs": []
        }
      },
      {
        "id": "googl_cost",
        "metric": "cost_of_revenue",
        "underlying_metric": null,
        "original_metric_label": "Cost of revenues",
        "value": 45766,
        "range": null,
        "reported_text": null,
        "qualifier": "exact",
        "sign_convention": "magnitude",
        "unit": "million",
        "unit_detail": null,
        "currency": "USD",
        "period": {"label": "Q4 2025", "type": "quarterly", "fiscal_year": 2025, "fiscal_quarter": 4, "start_date": null, "end_date": "2025-12-31"},
        "comparison": null,
        "scope": {"type": "company", "name": "Alphabet Inc.", "parent_name": null, "additional_dimensions": []},
        "accounting_basis": "GAAP",
        "basis_detail": null,
        "eps_type": "not_applicable",
        "reporting_status": "unknown",
        "observation_role": "calculation_input",
        "value_origin": "reported",
        "qualifiers": [],
        "provenance": {
          "extraction_type": "explicit",
          "evidence": [
            {
              "accession": "0001652044-26-000012",
              "document": "Exhibit 99.1",
              "section": "CONSOLIDATED STATEMENTS OF INCOME",
              "line": 197,
              "quote": "Cost of revenues | 40,613 | 45,766 | 146,306 | 162,535",
              "original_label": "Cost of revenues",
              "table_context": "CONSOLIDATED STATEMENTS OF INCOME; quarter ended December 31, 2024 and 2025 are the first two numeric columns; in millions."
            }
          ],
          "calculation_formula": null,
          "input_refs": []
        }
      }
    ],
    "guidance": [
      {
        "id": "googl_capex_2026",
        "metric": "capital_expenditure",
        "original_metric_label": "CapEx investments",
        "period": {"label": "2026", "type": "annual", "fiscal_year": 2026, "fiscal_quarter": null, "start_date": null, "end_date": null},
        "scope": {"type": "company", "name": "Alphabet Inc.", "parent_name": null, "additional_dimensions": []},
        "accounting_basis": "unknown",
        "basis_detail": null,
        "eps_type": "not_applicable",
        "current": {
          "value": null,
          "low": 175,
          "high": 185,
          "form": "range",
          "qualitative_text": null,
          "unit": "billion",
          "unit_detail": null,
          "currency": "USD",
          "qualifier": "exact",
          "tolerance": null,
          "provenance": {
            "extraction_type": "explicit",
            "evidence": [
              {
                "accession": "0001652044-26-000012",
                "document": "Exhibit 99.1",
                "section": null,
                "line": 82,
                "quote": "our 2026 CapEx investments are anticipated to be in the range of $175 to $185 billion.",
                "original_label": "CapEx investments",
                "table_context": null
              }
            ],
            "calculation_formula": null,
            "input_refs": []
          }
        },
        "previous": null,
        "reported_midpoint": null,
        "calculated_value_ids": [],
        "comparability": "unknown",
        "explicit_revision_status": "none_stated",
        "explicit_revision_evidence": [],
        "direction": "unknown",
        "additional_directions": [],
        "direction_basis": "unavailable",
        "direction_provenance": null,
        "assumptions": [
          {
            "description": "To meet customer demand and capitalize on growing opportunities.",
            "amount": null,
            "provenance": {
              "extraction_type": "explicit",
              "evidence": [
                {
                  "accession": "0001652044-26-000012",
                  "document": "Exhibit 99.1",
                  "section": null,
                  "line": 82,
                  "quote": "To meet customer demand and capitalize on the growing opportunities we have ahead of us",
                  "original_label": null,
                  "table_context": null
                }
              ],
              "calculation_formula": null,
              "input_refs": []
            }
          }
        ],
        "qualifiers": [],
        "provenance": {
          "extraction_type": "explicit",
          "evidence": [
            {
              "accession": "0001652044-26-000012",
              "document": "Exhibit 99.1",
              "section": null,
              "line": 82,
              "quote": "our 2026 CapEx investments are anticipated to be in the range of $175 to $185 billion.",
              "original_label": "CapEx investments",
              "table_context": null
            }
          ],
          "calculation_formula": null,
          "input_refs": []
        }
      }
    ]
  },
  "normalized_facts": [
    {
      "id": "googl_rev_normalized",
      "source_id": "googl_rev",
      "source_component": "value",
      "metric": "revenue",
      "value": 113828000000,
      "unit": "currency_units",
      "currency": "USD",
      "period": {"label": "Q4 2025", "type": "quarterly", "fiscal_year": 2025, "fiscal_quarter": 4, "start_date": null, "end_date": "2025-12-31"},
      "scope": {"type": "company", "name": "Alphabet Inc.", "parent_name": null, "additional_dimensions": []},
      "accounting_basis": "GAAP",
      "basis_detail": null,
      "rules": ["Multiply millions by 1,000,000; retain USD."],
      "provenance": {
        "extraction_type": "derived",
        "evidence": [
          {
            "accession": "0001652044-26-000012",
            "document": "Exhibit 99.1",
            "section": "CONSOLIDATED STATEMENTS OF INCOME",
            "line": 195,
            "quote": "Revenues | $96,469 | $113,828 | $350,018 | $402,836",
            "original_label": "Revenues",
            "table_context": "CONSOLIDATED STATEMENTS OF INCOME; quarter ended December 31, 2024 and 2025 are the first two numeric columns; in millions."
          }
        ],
        "calculation_formula": "113828 * 1000000",
        "input_refs": ["googl_rev"]
      }
    }
  ],
  "calculated_metrics": [
    {
      "id": "googl_gross_margin",
      "metric": "gross_margin",
      "underlying_metric": null,
      "original_metric_label": "Gross margin",
      "value": 59.79,
      "range": null,
      "reported_text": null,
      "qualifier": "exact",
      "sign_convention": "signed",
      "unit": "percent",
      "unit_detail": null,
      "currency": null,
      "period": {"label": "Q4 2025", "type": "quarterly", "fiscal_year": 2025, "fiscal_quarter": 4, "start_date": null, "end_date": "2025-12-31"},
      "comparison": null,
      "scope": {"type": "company", "name": "Alphabet Inc.", "parent_name": null, "additional_dimensions": []},
      "accounting_basis": "GAAP",
      "basis_detail": null,
      "eps_type": "not_applicable",
      "reporting_status": "unknown",
      "observation_role": "current",
      "value_origin": "calculated",
      "qualifiers": [],
      "provenance": {
        "extraction_type": "derived",
        "evidence": [
          {
            "accession": "0001652044-26-000012",
            "document": "Exhibit 99.1",
            "section": "CONSOLIDATED STATEMENTS OF INCOME",
            "line": 195,
            "quote": "Revenues | $96,469 | $113,828 | $350,018 | $402,836",
            "original_label": "Revenues",
            "table_context": "CONSOLIDATED STATEMENTS OF INCOME; quarter ended December 31, 2024 and 2025 are the first two numeric columns; in millions."
          },
          {
            "accession": "0001652044-26-000012",
            "document": "Exhibit 99.1",
            "section": "CONSOLIDATED STATEMENTS OF INCOME",
            "line": 197,
            "quote": "Cost of revenues | 40,613 | 45,766 | 146,306 | 162,535",
            "original_label": "Cost of revenues",
            "table_context": "CONSOLIDATED STATEMENTS OF INCOME; quarter ended December 31, 2024 and 2025 are the first two numeric columns; in millions."
          }
        ],
        "calculation_formula": "(revenue - cost_of_revenue) / revenue * 100",
        "input_refs": ["googl_rev", "googl_cost"]
      },
      "reported_counterpart_id": null
    }
  ]
}
```

### L3Harris

```json
{
  "extracted": {
    "guidance": [
      {
        "id": "lhx_revenue_2024",
        "metric": "revenue",
        "original_metric_label": "Revenue",
        "period": {"label": "2024", "type": "annual", "fiscal_year": 2024, "fiscal_quarter": null, "start_date": null, "end_date": null},
        "scope": {"type": "company", "name": "L3Harris Technologies, Inc.", "parent_name": null, "additional_dimensions": []},
        "accounting_basis": "GAAP",
        "basis_detail": null,
        "eps_type": "not_applicable",
        "current": {
          "value": null,
          "low": 21.1,
          "high": 21.3,
          "form": "range",
          "qualitative_text": null,
          "unit": "billion",
          "unit_detail": null,
          "currency": "USD",
          "qualifier": "exact",
          "tolerance": null,
          "provenance": {
            "extraction_type": "explicit",
            "evidence": [
              {
                "accession": "0000202058-24-000166",
                "document": "Exhibit 99.1",
                "section": null,
                "line": 77,
                "quote": "$21.1B - $21.3B (Prior: $21.0B - $21.3B)",
                "original_label": "Revenue",
                "table_context": "Revenue row; 2024 guidance column"
              }
            ],
            "calculation_formula": null,
            "input_refs": []
          }
        },
        "previous": {
          "value": null,
          "low": 21.0,
          "high": 21.3,
          "form": "range",
          "qualitative_text": null,
          "unit": "billion",
          "unit_detail": null,
          "currency": "USD",
          "qualifier": "exact",
          "tolerance": null,
          "provenance": {
            "extraction_type": "explicit",
            "evidence": [
              {
                "accession": "0000202058-24-000166",
                "document": "Exhibit 99.1",
                "section": null,
                "line": 77,
                "quote": "$21.1B - $21.3B (Prior: $21.0B - $21.3B)",
                "original_label": "Revenue",
                "table_context": "Revenue row; 2024 guidance column"
              }
            ],
            "calculation_formula": null,
            "input_refs": []
          }
        },
        "reported_midpoint": null,
        "calculated_value_ids": ["lhx_revenue_2024_midpoint"],
        "comparability": "comparable",
        "explicit_revision_status": "raised",
        "explicit_revision_evidence": [
          {
            "accession": "0000202058-24-000166",
            "document": "Exhibit 99.1",
            "section": null,
            "line": 60,
            "quote": "2024 revenue guidance range increased to $21.1B - $21.3B",
            "original_label": "revenue guidance",
            "table_context": null
          },
          {
            "accession": "0000202058-24-000166",
            "document": "Exhibit 99.1",
            "section": null,
            "line": 77,
            "quote": "$21.1B - $21.3B (Prior: $21.0B - $21.3B)",
            "original_label": "Revenue",
            "table_context": "Revenue row; 2024 guidance column"
          }
        ],
        "direction": "raised",
        "additional_directions": [],
        "direction_basis": "explicit",
        "direction_provenance": {
          "extraction_type": "explicit",
          "evidence": [
            {
              "accession": "0000202058-24-000166",
              "document": "Exhibit 99.1",
              "section": null,
              "line": 60,
              "quote": "2024 revenue guidance range increased to $21.1B - $21.3B",
              "original_label": "revenue guidance",
              "table_context": null
            },
            {
              "accession": "0000202058-24-000166",
              "document": "Exhibit 99.1",
              "section": null,
              "line": 77,
              "quote": "$21.1B - $21.3B (Prior: $21.0B - $21.3B)",
              "original_label": "Revenue",
              "table_context": "Revenue row; 2024 guidance column"
            }
          ],
          "calculation_formula": null,
          "input_refs": []
        },
        "assumptions": [],
        "qualifiers": [],
        "provenance": {
          "extraction_type": "explicit",
          "evidence": [
            {
              "accession": "0000202058-24-000166",
              "document": "Exhibit 99.1",
              "section": null,
              "line": 60,
              "quote": "2024 revenue guidance range increased to $21.1B - $21.3B",
              "original_label": "revenue guidance",
              "table_context": null
            },
            {
              "accession": "0000202058-24-000166",
              "document": "Exhibit 99.1",
              "section": null,
              "line": 77,
              "quote": "$21.1B - $21.3B (Prior: $21.0B - $21.3B)",
              "original_label": "Revenue",
              "table_context": "Revenue row; 2024 guidance column"
            }
          ],
          "calculation_formula": null,
          "input_refs": []
        }
      },
      {
        "id": "lhx_sas_margin_2024",
        "metric": "operating_margin",
        "original_metric_label": "Operating margin",
        "period": {"label": "2024", "type": "annual", "fiscal_year": 2024, "fiscal_quarter": null, "start_date": null, "end_date": null},
        "scope": {"type": "segment", "name": "Space & Airborne Systems", "parent_name": "L3Harris Technologies, Inc.", "additional_dimensions": []},
        "accounting_basis": "unknown",
        "basis_detail": null,
        "eps_type": "not_applicable",
        "current": {
          "value": null,
          "low": null,
          "high": null,
          "form": "qualitative",
          "qualitative_text": "low 12%",
          "unit": "percent",
          "unit_detail": null,
          "currency": null,
          "qualifier": "unknown",
          "tolerance": null,
          "provenance": {
            "extraction_type": "explicit",
            "evidence": [
              {
                "accession": "0000202058-24-000166",
                "document": "Exhibit 99.1",
                "section": "SEGMENT RESULTS AND GUIDANCE",
                "line": 121,
                "quote": "low 12%",
                "original_label": "Operating margin",
                "table_context": "SAS; 2024 Guidance column"
              }
            ],
            "calculation_formula": null,
            "input_refs": []
          }
        },
        "previous": null,
        "reported_midpoint": null,
        "calculated_value_ids": [],
        "comparability": "unknown",
        "explicit_revision_status": "none_stated",
        "explicit_revision_evidence": [],
        "direction": "unknown",
        "additional_directions": [],
        "direction_basis": "unavailable",
        "direction_provenance": null,
        "assumptions": [],
        "qualifiers": [],
        "provenance": {
          "extraction_type": "explicit",
          "evidence": [
            {
              "accession": "0000202058-24-000166",
              "document": "Exhibit 99.1",
              "section": "SEGMENT RESULTS AND GUIDANCE",
              "line": 121,
              "quote": "low 12%",
              "original_label": "Operating margin",
              "table_context": "SAS; 2024 Guidance column"
            }
          ],
          "calculation_formula": null,
          "input_refs": []
        }
      }
    ]
  },
  "calculated_metrics": [
    {
      "id": "lhx_revenue_2024_midpoint",
      "metric": "guidance_midpoint",
      "underlying_metric": "revenue",
      "original_metric_label": "Revenue",
      "value": 21.2,
      "range": null,
      "reported_text": null,
      "qualifier": "exact",
      "sign_convention": "signed",
      "unit": "billion",
      "unit_detail": null,
      "currency": "USD",
      "period": {"label": "2024", "type": "annual", "fiscal_year": 2024, "fiscal_quarter": null, "start_date": null, "end_date": null},
      "comparison": null,
      "scope": {"type": "company", "name": "L3Harris Technologies, Inc.", "parent_name": null, "additional_dimensions": []},
      "accounting_basis": "GAAP",
      "basis_detail": null,
      "eps_type": "not_applicable",
      "reporting_status": "unknown",
      "observation_role": "current",
      "value_origin": "calculated",
      "qualifiers": [],
      "provenance": {
        "extraction_type": "derived",
        "evidence": [
          {
            "accession": "0000202058-24-000166",
            "document": "Exhibit 99.1",
            "section": null,
            "line": 77,
            "quote": "$21.1B - $21.3B (Prior: $21.0B - $21.3B)",
            "original_label": "Revenue",
            "table_context": "Revenue row; 2024 guidance column"
          }
        ],
        "calculation_formula": "(21.1 + 21.3) / 2",
        "input_refs": ["lhx_revenue_2024.current"]
      },
      "reported_counterpart_id": null
    }
  ]
}
```

### Marvell

```json
{
  "extracted": {
    "guidance": [
      {
        "id": "mrvl_revenue_q1fy26",
        "metric": "revenue",
        "original_metric_label": "Net revenue",
        "period": {"label": "first quarter of fiscal 2026", "type": "quarterly", "fiscal_year": 2026, "fiscal_quarter": 1, "start_date": null, "end_date": null},
        "scope": {"type": "company", "name": "Marvell Technology, Inc.", "parent_name": null, "additional_dimensions": []},
        "accounting_basis": "unknown",
        "basis_detail": null,
        "eps_type": "not_applicable",
        "current": {
          "value": 1.875,
          "low": null,
          "high": null,
          "form": "point",
          "qualitative_text": null,
          "unit": "billion",
          "unit_detail": null,
          "currency": "USD",
          "qualifier": "approximate",
          "tolerance": {"value": 2, "unit": "percent"},
          "provenance": {
            "extraction_type": "explicit",
            "evidence": [
              {
                "accession": "0001193125-25-113881",
                "document": "Exhibit 99.1",
                "section": null,
                "line": 66,
                "quote": "The Company also reaffirmed the midpoint of its revenue outlook for the first quarter of fiscal 2026, as previously provided on March 5, 2025, and",
                "original_label": "revenue outlook",
                "table_context": null
              },
              {
                "accession": "0001193125-25-113881",
                "document": "Exhibit 99.1",
                "section": null,
                "line": 67,
                "quote": "announced a narrower guidance range. Net revenue is now expected to be approximately $1.875 billion, within a range of +/- 2%, compared to the prior range of +/- 5%.",
                "original_label": "Net revenue",
                "table_context": null
              }
            ],
            "calculation_formula": null,
            "input_refs": []
          }
        },
        "previous": {
          "value": 1.875,
          "low": null,
          "high": null,
          "form": "point",
          "qualitative_text": null,
          "unit": "billion",
          "unit_detail": null,
          "currency": "USD",
          "qualifier": "approximate",
          "tolerance": {"value": 5, "unit": "percent"},
          "provenance": {
            "extraction_type": "explicit",
            "evidence": [
              {
                "accession": "0001193125-25-113881",
                "document": "Exhibit 99.1",
                "section": null,
                "line": 66,
                "quote": "The Company also reaffirmed the midpoint of its revenue outlook for the first quarter of fiscal 2026, as previously provided on March 5, 2025, and",
                "original_label": "revenue outlook",
                "table_context": null
              },
              {
                "accession": "0001193125-25-113881",
                "document": "Exhibit 99.1",
                "section": null,
                "line": 67,
                "quote": "announced a narrower guidance range. Net revenue is now expected to be approximately $1.875 billion, within a range of +/- 2%, compared to the prior range of +/- 5%.",
                "original_label": "Net revenue",
                "table_context": null
              }
            ],
            "calculation_formula": null,
            "input_refs": []
          }
        },
        "reported_midpoint": {
          "value": 1.875,
          "low": null,
          "high": null,
          "form": "point",
          "qualitative_text": null,
          "unit": "billion",
          "unit_detail": null,
          "currency": "USD",
          "qualifier": "approximate",
          "tolerance": null,
          "provenance": {
            "extraction_type": "explicit",
            "evidence": [
              {
                "accession": "0001193125-25-113881",
                "document": "Exhibit 99.1",
                "section": null,
                "line": 66,
                "quote": "The Company also reaffirmed the midpoint of its revenue outlook for the first quarter of fiscal 2026, as previously provided on March 5, 2025, and",
                "original_label": "revenue outlook",
                "table_context": null
              },
              {
                "accession": "0001193125-25-113881",
                "document": "Exhibit 99.1",
                "section": null,
                "line": 67,
                "quote": "announced a narrower guidance range. Net revenue is now expected to be approximately $1.875 billion, within a range of +/- 2%, compared to the prior range of +/- 5%.",
                "original_label": "Net revenue",
                "table_context": null
              }
            ],
            "calculation_formula": null,
            "input_refs": []
          }
        },
        "calculated_value_ids": ["mrvl_current_low", "mrvl_current_high"],
        "comparability": "comparable",
        "explicit_revision_status": "narrowed",
        "explicit_revision_evidence": [
          {
            "accession": "0001193125-25-113881",
            "document": "Exhibit 99.1",
            "section": null,
            "line": 66,
            "quote": "The Company also reaffirmed the midpoint of its revenue outlook for the first quarter of fiscal 2026, as previously provided on March 5, 2025, and",
            "original_label": "revenue outlook",
            "table_context": null
          },
          {
            "accession": "0001193125-25-113881",
            "document": "Exhibit 99.1",
            "section": null,
            "line": 67,
            "quote": "announced a narrower guidance range. Net revenue is now expected to be approximately $1.875 billion, within a range of +/- 2%, compared to the prior range of +/- 5%.",
            "original_label": "Net revenue",
            "table_context": null
          }
        ],
        "direction": "narrowed",
        "additional_directions": ["reaffirmed"],
        "direction_basis": "explicit",
        "direction_provenance": {
          "extraction_type": "explicit",
          "evidence": [
            {
              "accession": "0001193125-25-113881",
              "document": "Exhibit 99.1",
              "section": null,
              "line": 66,
              "quote": "The Company also reaffirmed the midpoint of its revenue outlook for the first quarter of fiscal 2026, as previously provided on March 5, 2025, and",
              "original_label": "revenue outlook",
              "table_context": null
            },
            {
              "accession": "0001193125-25-113881",
              "document": "Exhibit 99.1",
              "section": null,
              "line": 67,
              "quote": "announced a narrower guidance range. Net revenue is now expected to be approximately $1.875 billion, within a range of +/- 2%, compared to the prior range of +/- 5%.",
              "original_label": "Net revenue",
              "table_context": null
            }
          ],
          "calculation_formula": null,
          "input_refs": []
        },
        "assumptions": [],
        "qualifiers": ["The reaffirmation applies to the midpoint; the range narrowed."],
        "provenance": {
          "extraction_type": "explicit",
          "evidence": [
            {
              "accession": "0001193125-25-113881",
              "document": "Exhibit 99.1",
              "section": null,
              "line": 66,
              "quote": "The Company also reaffirmed the midpoint of its revenue outlook for the first quarter of fiscal 2026, as previously provided on March 5, 2025, and",
              "original_label": "revenue outlook",
              "table_context": null
            },
            {
              "accession": "0001193125-25-113881",
              "document": "Exhibit 99.1",
              "section": null,
              "line": 67,
              "quote": "announced a narrower guidance range. Net revenue is now expected to be approximately $1.875 billion, within a range of +/- 2%, compared to the prior range of +/- 5%.",
              "original_label": "Net revenue",
              "table_context": null
            }
          ],
          "calculation_formula": null,
          "input_refs": []
        }
      }
    ]
  },
  "calculated_metrics": [
    {
      "id": "mrvl_current_low",
      "metric": "guidance_low",
      "underlying_metric": "revenue",
      "original_metric_label": "Net revenue",
      "value": 1.8375,
      "range": null,
      "reported_text": null,
      "qualifier": "exact",
      "sign_convention": "signed",
      "unit": "billion",
      "unit_detail": null,
      "currency": "USD",
      "period": {"label": "first quarter of fiscal 2026", "type": "quarterly", "fiscal_year": 2026, "fiscal_quarter": 1, "start_date": null, "end_date": null},
      "comparison": null,
      "scope": {"type": "company", "name": "Marvell Technology, Inc.", "parent_name": null, "additional_dimensions": []},
      "accounting_basis": "unknown",
      "basis_detail": null,
      "eps_type": "not_applicable",
      "reporting_status": "unknown",
      "observation_role": "current",
      "value_origin": "calculated",
      "qualifiers": [],
      "provenance": {
        "extraction_type": "derived",
        "evidence": [
          {
            "accession": "0001193125-25-113881",
            "document": "Exhibit 99.1",
            "section": null,
            "line": 66,
            "quote": "The Company also reaffirmed the midpoint of its revenue outlook for the first quarter of fiscal 2026, as previously provided on March 5, 2025, and",
            "original_label": "revenue outlook",
            "table_context": null
          },
          {
            "accession": "0001193125-25-113881",
            "document": "Exhibit 99.1",
            "section": null,
            "line": 67,
            "quote": "announced a narrower guidance range. Net revenue is now expected to be approximately $1.875 billion, within a range of +/- 2%, compared to the prior range of +/- 5%.",
            "original_label": "Net revenue",
            "table_context": null
          }
        ],
        "calculation_formula": "1.875 * (1 - 0.02)",
        "input_refs": ["mrvl_revenue_q1fy26.current"]
      },
      "reported_counterpart_id": null
    },
    {
      "id": "mrvl_current_high",
      "metric": "guidance_high",
      "underlying_metric": "revenue",
      "original_metric_label": "Net revenue",
      "value": 1.9125,
      "range": null,
      "reported_text": null,
      "qualifier": "exact",
      "sign_convention": "signed",
      "unit": "billion",
      "unit_detail": null,
      "currency": "USD",
      "period": {"label": "first quarter of fiscal 2026", "type": "quarterly", "fiscal_year": 2026, "fiscal_quarter": 1, "start_date": null, "end_date": null},
      "comparison": null,
      "scope": {"type": "company", "name": "Marvell Technology, Inc.", "parent_name": null, "additional_dimensions": []},
      "accounting_basis": "unknown",
      "basis_detail": null,
      "eps_type": "not_applicable",
      "reporting_status": "unknown",
      "observation_role": "current",
      "value_origin": "calculated",
      "qualifiers": [],
      "provenance": {
        "extraction_type": "derived",
        "evidence": [
          {
            "accession": "0001193125-25-113881",
            "document": "Exhibit 99.1",
            "section": null,
            "line": 66,
            "quote": "The Company also reaffirmed the midpoint of its revenue outlook for the first quarter of fiscal 2026, as previously provided on March 5, 2025, and",
            "original_label": "revenue outlook",
            "table_context": null
          },
          {
            "accession": "0001193125-25-113881",
            "document": "Exhibit 99.1",
            "section": null,
            "line": 67,
            "quote": "announced a narrower guidance range. Net revenue is now expected to be approximately $1.875 billion, within a range of +/- 2%, compared to the prior range of +/- 5%.",
            "original_label": "Net revenue",
            "table_context": null
          }
        ],
        "calculation_formula": "1.875 * (1 + 0.02)",
        "input_refs": ["mrvl_revenue_q1fy26.current"]
      },
      "reported_counterpart_id": null
    }
  ]
}
```

### Supermicro

```json
{
  "extracted": {
    "guidance": [
      {
        "id": "smci_sales_fy26",
        "metric": "revenue",
        "original_metric_label": "net sales",
        "period": {"label": "fiscal year 2026", "type": "annual", "fiscal_year": 2026, "fiscal_quarter": null, "start_date": null, "end_date": null},
        "scope": {"type": "company", "name": "Super Micro Computer, Inc.", "parent_name": null, "additional_dimensions": []},
        "accounting_basis": "unknown",
        "basis_detail": null,
        "eps_type": "not_applicable",
        "current": {
          "value": null,
          "low": 38.9,
          "high": 40.4,
          "form": "range",
          "qualitative_text": null,
          "unit": "billion",
          "unit_detail": null,
          "currency": "USD",
          "qualifier": "exact",
          "tolerance": null,
          "provenance": {
            "extraction_type": "explicit",
            "evidence": [
              {
                "accession": "0001375365-26-000013",
                "document": "Exhibit 99.1",
                "section": "Business Outlook",
                "line": 63,
                "quote": "For fiscal year 2026, the Company expects net sales in the range of $38.9 billion to $40.4 billion.",
                "original_label": "net sales",
                "table_context": null
              }
            ],
            "calculation_formula": null,
            "input_refs": []
          }
        },
        "previous": null,
        "reported_midpoint": null,
        "calculated_value_ids": [],
        "comparability": "unknown",
        "explicit_revision_status": "updated",
        "explicit_revision_evidence": [
          {
            "accession": "0001375365-26-000013",
            "document": "Exhibit 99.1",
            "section": "Forward Looking Statements and Other Disclosures",
            "line": 68,
            "quote": "updated full year fiscal 2026 guidance",
            "original_label": "full year fiscal 2026 guidance",
            "table_context": null
          }
        ],
        "direction": "updated_with_unknown_direction",
        "additional_directions": [],
        "direction_basis": "explicit",
        "direction_provenance": {
          "extraction_type": "explicit",
          "evidence": [
            {
              "accession": "0001375365-26-000013",
              "document": "Exhibit 99.1",
              "section": "Forward Looking Statements and Other Disclosures",
              "line": 68,
              "quote": "updated full year fiscal 2026 guidance",
              "original_label": "full year fiscal 2026 guidance",
              "table_context": null
            }
          ],
          "calculation_formula": null,
          "input_refs": []
        },
        "assumptions": [],
        "qualifiers": [],
        "provenance": {
          "extraction_type": "explicit",
          "evidence": [
            {
              "accession": "0001375365-26-000013",
              "document": "Exhibit 99.1",
              "section": "Business Outlook",
              "line": 63,
              "quote": "For fiscal year 2026, the Company expects net sales in the range of $38.9 billion to $40.4 billion.",
              "original_label": "net sales",
              "table_context": null
            },
            {
              "accession": "0001375365-26-000013",
              "document": "Exhibit 99.1",
              "section": "Forward Looking Statements and Other Disclosures",
              "line": 68,
              "quote": "updated full year fiscal 2026 guidance",
              "original_label": "full year fiscal 2026 guidance",
              "table_context": null
            }
          ],
          "calculation_formula": null,
          "input_refs": []
        }
      }
    ],
    "risks_and_outlook": [
      {
        "id": "smci_export_review",
        "kind": "risk",
        "statement": "The Board is independently reviewing certain transactions involving export controls; the outcome could affect forecasts, current preliminary results and prior periods.",
        "scope": {"type": "company", "name": "Super Micro Computer, Inc.", "parent_name": null, "additional_dimensions": []},
        "period": {"label": "unspecified", "type": "unspecified", "fiscal_year": null, "fiscal_quarter": null, "start_date": null, "end_date": null},
        "related_ids": ["smci_sales_fy26"],
        "provenance": {
          "extraction_type": "explicit",
          "evidence": [
            {
              "accession": "0001375365-26-000013",
              "document": "Exhibit 99.1",
              "section": "Forward Looking Statements and Other Disclosures",
              "line": 68,
              "quote": "the Board is conducting an independent review of certain transactions in connection with export-control issues. The outcome of that investigation could affect our forecasts, these preliminary results and prior period results.",
              "original_label": null,
              "table_context": null
            }
          ],
          "calculation_formula": null,
          "input_refs": []
        }
      }
    ]
  },
  "assessments": [
    {
      "subject_id": "smci_export_review",
      "confidence": {"level": "high", "rationale": "The value and its context are stated directly in the cited passage."},
      "novelty": {
        "status": "repeated",
        "compared_accessions": [],
        "previous_evidence": [],
        "rationale": "The current filing introduces this disclosure with 'As the Company has disclosed'."
      }
    }
  ],
  "interpretations": [
    {
      "id": "smci_interpretation",
      "subject_ids": ["smci_export_review"],
      "statement": "The independent review adds uncertainty to the reported preliminary results and the fiscal 2026 outlook.",
      "business_implication": "negative",
      "rationale": "The filing states that the outcome could affect forecasts, preliminary results and prior periods.",
      "provenance": {
        "extraction_type": "derived",
        "evidence": [
          {
            "accession": "0001375365-26-000013",
            "document": "Exhibit 99.1",
            "section": "Forward Looking Statements and Other Disclosures",
            "line": 68,
            "quote": "the Board is conducting an independent review of certain transactions in connection with export-control issues. The outcome of that investigation could affect our forecasts, these preliminary results and prior period results.",
            "original_label": null,
            "table_context": null
          }
        ],
        "calculation_formula": null,
        "input_refs": ["smci_export_review"]
      }
    }
  ]
}
```

## 5. Calculation policy

Only the following calculations are permitted. The LLM extracts reported values; deterministic code performs calculations.

| Result | Formula and conditions |
|---|---|
| Gross profit | Revenue minus cost of revenue. Convert cost of revenue to a positive magnitude first, based on its documented sign convention. |
| Gross margin | Gross profit divided by revenue, or revenue minus cost of revenue divided by revenue, multiplied by 100. |
| Operating income | Gross profit minus total operating expenses, only when the filing identifies those expenses as the complete set between gross profit and operating income. |
| Operating margin | Operating income divided by revenue, multiplied by 100. |
| Revenue growth | Current revenue minus prior revenue, divided by prior revenue, multiplied by 100. |
| EPS growth | Current EPS minus prior EPS, divided by prior EPS, multiplied by 100. Both must be basic or both diluted, with the same accounting basis and variant. |
| Other growth | The same growth formula may be applied to net income, operating income, operating cash flow and other like-for-like financial metrics. Store as `metric_growth` with `underlying_metric`. |
| Margin changes | Current margin minus prior margin, in percentage points. Multiply by 100 to express basis points. |
| Free cash flow | Operating cash flow minus capital expenditure, only when capital expenditure is a separately identified cash amount and the company defines free cash flow in this way or the result is explicitly labeled as a standard calculation. Prefer the company's reported definition. |
| Working capital | Current assets minus current liabilities at the same balance-sheet date. |
| Book-to-bill | Orders divided by revenue for the same period and scope, only when both use compatible definitions. |
| Guidance bounds | Center minus and plus the disclosed tolerance. |
| Guidance midpoint | Lower bound plus upper bound, divided by two, for a bounded range. |
| Guidance width change | Current range width minus previous range width. |

These formulas are also listed in the machine-readable `x-calculation-policy`.

Every calculation requires all inputs to be present, compatible and unambiguous:

- Inputs must have the same accounting basis. GAAP and non-GAAP values are never combined. Different non-GAAP variants, such as L3Harris non-GAAP EPS and pension-adjusted non-GAAP EPS, remain separate.
- A narrow denominator exception applies to margins: reported revenue may be the denominator of a non-GAAP margin when the filing's own reconciliation or definition shows that the non-GAAP measure uses that same revenue, and no separate adjusted revenue is disclosed. The result is labeled non-GAAP and the justification is retained. Without that evidence, skip the calculation.
- Same-period ratios require the same period and period type. Growth and margin changes require comparable periods, such as Q3 against the previous year's Q3 or nine months against the previous year's nine months.
- Scope and currency must match. Units are normalized before calculation. Currency conversion is not performed.
- Margin and growth denominators must be greater than zero. If prior EPS is zero or negative, retain the absolute change only if both values are available, and omit percentage growth.
- Do not calculate exact results from inequalities, qualitative guidance or unknown values. Approximate inputs produce approximate results.
- Use the most precise compatible inputs and round only the final result. Alphabet's operating-margin change should use income-statement values rather than the highlights table rounded to whole percentages.
- If any input is preliminary, the calculated result is preliminary.
- If a reported value already exists, it remains the primary value. A calculated counterpart may be stored separately and linked through `reported_counterpart_id`. Differences beyond rounding are flagged.
- If inputs are missing or ambiguous, omit the calculated metric. Do not fill missing periods, segments, tax effects or previous guidance.

Supermicro's combined "capital expenditures and investments" of $97 million would not be treated as pure capital expenditure for calculating free cash flow.

### Calculated guidance direction

When the company does not state a direction but comparable current and previous numerical guidance are available, compare normalized bounds:

- Both bounds unchanged: leave direction `unknown`, because reaffirmation requires an explicit statement.
- Neither bound decreases and at least one increases: `raised`.
- Neither bound increases and at least one decreases: `lowered`.
- Lower bound increases and upper bound decreases: `narrowed`.
- Lower bound decreases and upper bound increases: `widened`.
- If a raised or lowered range also becomes narrower or wider, record the width change in `additional_directions`.

The resulting direction uses derived provenance. Qualitative guidance is preserved as text; any inferred direction goes into `interpretations`.

## 6. Deduplication and parent/component relationships

The identity of a financial fact is the combination of canonical metric, original metric definition, period, comparison, scope, accounting basis and variant, EPS type, and reporting status. Repeated disclosures of the same fact across the 8-K and exhibits are merged into one record with multiple evidence entries.

A rounded narrative value and a more precise table value remain distinguishable. Keep the more precise value as the primary record and either attach the rounded quotation as additional evidence or retain the rounded record with a `rounded_version_of` relationship. If two values conflict beyond rounding, retain both and add `conflicts_with`.

Quarterly, year-to-date, annual and instant values are separate facts. GAAP and non-GAAP values are separate. A segment value and a consolidated value are separate even if their numbers happen to match.

Orders, book-to-bill and backlog can be stored as numerical financial facts and linked to a development describing the commercial context. The development references the financial fact through `related_ids`; it does not create a second independent numerical value.

Each unusual item has a `hierarchy_role` and, for components, a `parent_id`. The hierarchy must be acyclic, and components must have compatible periods and tax bases.

- Boeing's Commercial Airplanes charge of $3.0 billion is a total with complete components of $2.6 billion for the 777 schedule and $0.4 billion for the 767.
- Boeing's Defense, Space & Security charge of $2.0 billion has disclosed components of $0.9 billion for T-7A and $0.7 billion for KC-46A. Its breakdown is partial. The remaining $0.4 billion is not assigned to Commercial Crew or MQ-25.
- The KC-46A charge reflects the decision to end 767 freighter production, but it belongs to the defense total. It is linked to the 767 decision as a related cause, without making it a component of the Commercial Airplanes charge.
- L3Harris's $305 million of significant and non-recurring items comprises $210 million, $25 million, $29 million and $41 million.
- Alphabet's $2.3 billion equity-securities gain stores its disclosed tax, net-income and EPS effects in `impacts`. These effects describe the same gain and are not added together.

For aggregation, select either a parent or a set of its components. If a parent is absent, sum only explicitly disclosed, non-overlapping components and identify the result as incomplete when appropriate. Charges already included in operating income or net income link to that result with `included_in_financial_result` and are not subtracted again. The same rule applies to segment, product and geographic breakdowns: these are alternative views of revenue and cannot be added across views.

## 7. Source provenance rules

Every extracted, normalized and calculated record carries `provenance`. Each evidence entry identifies the accession, the 8-K or exhibit, the section when available, a verbatim quotation and the original source label when applicable.

- A quotation must be a contiguous passage from the named document. Use multiple evidence entries for multiple passages instead of joining them with ellipses.
- A table quotation must contain the recorded value and include `table_context` identifying the column, period and unit. This addresses the earlier revised-extraction issue in which some quotations cited the wrong table rows.
- Preserve the original label even when mapping to a canonical metric. Derived metrics may use a standard name as `original_metric_label`; their evidence retains the labels of the inputs.
- Explicit records have `extraction_type: explicit`, null formula and no input references. Derived records have a formula, input references and evidence tracing back to the inputs.
- Previous guidance and novelty comparisons may cite an earlier filing from the same company only if that filing was available before the current decision time. Each such evidence entry retains its own accession.
- Current-filing-only extraction and extraction with historical context should be run as separate, identified configurations.
- A record for a previously disclosed risk that is no longer disclosed cites the earlier filing. Its assessment lists the current and earlier accessions compared.
- Validation should reject missing references, duplicate IDs, quotations absent from the cited document, mismatched accessions and calculations whose inputs violate the policy.

## 8. Risks of over-extraction and boilerplate

A broader schema can produce very large outputs and increase unsupported inferences. The future extraction instructions should prioritize:

- Current-quarter headline results and material annual or year-to-date results.
- All disclosed guidance for material metrics.
- Segment, product and geographic results that the company highlights or that show material changes.
- Material charges, liquidity changes, financing and capital returns.
- Specific operational and commercial developments.
- Company-specific risks and changes in management outlook.

Comparative values should be extracted when needed to explain a reported change or support an allowed calculation. Routine financial-statement lines with no material significance can be omitted. Materiality should consider both size and qualitative importance; an unquantified certification delay or regulatory review can be material.

Exclude standard safe-harbor language, generic lists of possible risks, company boilerplate descriptions, conference-call logistics and repeated promotional statements. Record a management statement when it contains a specific business development or outlook. Promotional wording should remain attributed to management.

Set a review threshold for unusually large outputs rather than silently truncating them. If a filing exceeds the model's output limit, split extraction by document section and merge the results using the deduplication rules. Monitor the share of `other` categories, duplicate rates, unsupported quotations and the number of facts per filing.

## 9. Compatibility considerations with the existing pipeline

The original files `extraction/prompt.md`, `extraction/extraction_schema.py`, `extraction/filing_extractor.py` and `data/extracted_filings/` would remain unchanged. The earlier revised pipeline in `extraction_v2/` would also remain available as a separate version. A future implementation should use a new module and output directory, with `schema_version` distinguishing formats.

A read-only adapter could project Version 2 into the original structure for existing models:

| Original field | Version 2 source |
|---|---|
| `revenue_actual`, `eps_actual` | Current-quarter consolidated financial facts; EPS restricted to diluted EPS |
| `gross_margin_actual`, `operating_margin_actual` | Current-quarter consolidated margins, selecting reported values first |
| `gross_margin_change`, `operating_margin_change` | Consolidated margin changes with the corresponding comparison |
| `revenue_guidance`, `eps_guidance` | Consolidated guidance for those metrics |
| `contract_order_value`, `backlog`, `backlog_change` | Specific contract awards and backlog facts |
| `guidance_direction`, `guidance_magnitude` | Optional summary derived from individual guidance records |

This projection loses information and should be used only for compatibility. Boeing's EPS is unspecified as basic or diluted; the original extraction retained it, so an adapter would need a documented choice for that case. Original `maintained` corresponds to `reaffirmed`, and original `unclear` corresponds to `unknown` or `updated_with_unknown_direction`. Original inferred values have no direct equivalent in the extracted layer and would need to be preserved as legacy metadata or mapped to interpretations.

The original schema allows one filing-level guidance direction. Any derived summary should define which metrics receive priority and return a mixed summary when directions differ. Existing models, simulations and historical results should continue to read their original inputs. New features would require a separately versioned dataset and evaluation.

Human audit records refer to original JSON paths. Future audits should use Version 2 record IDs and separate audit files, preserving existing verdicts.

## 10. Test plan for a future controlled extraction comparison

1. **Freeze inputs.** Save hashes of the raw filings, original prompt, original outputs and audit inventory. Use the same five filings and the same source documents for both versions.
2. **Create a reference set.** Have a human reviewer confirm the 210 audited facts and add any newly identified material facts before seeing Version 2 outputs. Mark each reference fact as reported, calculated or interpretive.
3. **Separate configurations.** Run the original extractor and the proposed Version 2 extractor on current-filing-only inputs. Run a third configuration that gives Version 2 access to eligible earlier filings, to measure the effect of historical context separately.
4. **Control model settings.** Use the same model version, temperature and input documents where possible. Repeat each run, for example three times, to measure variability. Save prompts, model identifiers, parameters and raw responses.
5. **Validate structure and evidence.** Check JSON Schema, unique IDs, references, verbatim quotations, table-column alignment, units, signs, accounting bases and calculation inputs.
6. **Score extraction.** Match output records to reference facts by metric, scope, period and basis. Report precision, recall and full versus partial capture, overall and by company and category. Score the shared original fields separately to detect regressions.
7. **Score additional dimensions.** Evaluate guidance direction, preliminary versus future information, charge hierarchies, duplicate rates, boilerplate rates, novelty and confidence calibration.
8. **Run targeted cases.** Include mixed GAAP and non-GAAP inputs, missing denominators, negative prior EPS, qualitative guidance, withdrawn guidance, simultaneous reaffirmation and narrowing, partial charge breakdowns, conflicting values, and a previously disclosed risk that disappears.
9. **Use held-out filings.** Evaluate on additional companies and periods that were not used to design the schema. The five audited filings are a development set.
10. **Review and decide.** Blind reviewers to the extraction version where feasible. Record disagreements and adjudication. Set acceptance thresholds before the test, including no loss of accuracy on shared fields and no unsupported values in critical financial fields.
11. **Report cost and limitations.** Compare tokens, runtime and review effort. Keep this evaluation limited to extraction quality; any predictive evaluation would be a separate study.

## Design coverage test on the five audited filings

This test checks whether the proposed structure can represent each of the 210 inventoried facts. It does not measure extraction accuracy, recall or precision.

The groups below are mutually exclusive. **Direct** means the disclosed fact can be stored from the filing without calculating its value. **Calculation** means the inventoried item includes a value that is not printed and must be calculated. **Interpretation** means assigning the directional meaning of a disclosed change requires judgment; the underlying wording can still be preserved directly. **Unsupported** means the schema cannot retain the information.

| Filing | Inventoried facts | Direct representation | Requires calculation | Requires interpretation | Unsupported |
|---|---:|---:|---:|---:|---:|
| BA | 22 | 22 | 0 | 0 | 0 |
| GOOGL | 59 | 56 | 3 | 0 | 0 |
| LHX | 75 | 70 | 1 | 4 | 0 |
| MRVL | 5 | 5 | 0 | 0 | 0 |
| SMCI | 49 | 43 | 6 | 0 | 0 |
| Total | 210 | 196 | 10 | 4 | 0 |

All 210 inventoried facts can be represented. The interpretation group can preserve the source statements without choosing a direction; only the assignment of a direction requires interpretation.

Calculation items:

- **GOOGL #14:** gross margin = (113,828 − 45,766) / 113,828 = 59.79%.
- **GOOGL #15:** gross-margin change = 1.89 percentage points year over year, using both years' revenue and cost of revenue.
- **GOOGL #17:** operating-margin change = −0.54 percentage points year over year.
- **LHX #14:** reported cost of revenue is stored directly; gross margin = (5,292 − 3,873) / 5,292 = 26.81%.
- **SMCI #12, #13 and #15:** gross-margin changes of 0.3, 3.6 and 0.4 percentage points, using matching accounting bases.
- **SMCI #16:** operating margin = 625,868 / 10,243,014 = 6.11%.
- **SMCI #17:** operating-margin improvement of approximately 2.92 percentage points year over year.
- **SMCI #18:** non-GAAP operating income = 1,030,202 − 278,400 = 751,802 thousand. Dividing by reported revenue gives approximately 7.34%, subject to the denominator rule in section 5.

Interpretation items: **LHX #50, #51, #52 and #54**. These disclose changes between qualitative margin descriptions, or between a numerical range and an approximate point. Store the current and previous expressions as disclosed and place any inferred direction in `interpretations`.

Optional calculations and interpretations can be added to other facts, such as guidance midpoints or an assessment of business implications. Those optional additions do not change the classification of the underlying fact.

### Mapping by category

| Audit category | Proposed location |
|---|---|
| A. Financial results | `extracted.financial_facts`; calculated items in `calculated_metrics` |
| B. Segment and geographic results | `extracted.financial_facts` with named scopes; qualitative segment commentary in `extracted.developments` |
| C. Guidance and outlook | `extracted.guidance`, including assumptions and previous guidance |
| D. Charges and unusual items | `extracted.unusual_items`, with parent and component links |
| E. Operational developments | `extracted.developments`; numerical targets may also use `extracted.guidance` |
| F. Commercial developments | `extracted.developments`; numerical orders, book-to-bill and usage metrics in `extracted.financial_facts` |
| G. Management commentary and risks | `extracted.risks_and_outlook`, with separate novelty assessments |

### Filing-specific notes

- **Boeing:** All 22 facts are directly representable. Preliminary results remain financial facts. The 777X and 767 charges link to the Commercial Airplanes total. The 777-8 freighter delivery in 2028 can be recorded as an anticipated delivery schedule.
- **Alphabet:** Bounds such as YouTube revenue exceeding $60 billion retain `greater_than`. Google Cloud's annual run rate uses period type `run_rate`. Usage statistics use `operating_kpi` with unit details.
- **L3Harris:** Pension-adjusted EPS is a separate non-GAAP variant. Qualitative guidance retains its original wording. Item 14 contains both reported cost of revenue and a possible calculated gross margin, so it is counted under calculation.
- **Marvell:** The filing contains no historical actual results. Its guidance preserves both reaffirmation of the midpoint and narrowing of the range. The Investor Day postponement is a specific management-outlook or risk record.
- **Supermicro:** Preliminary status applies to the reported results. Full-year guidance is stored as `updated_with_unknown_direction`, preserving the source ambiguity. The export-control review is retained even though it appears within the forward-looking statements section.

### Appendix: item-by-item coverage

Numbers refer to the corresponding filing's inventory in the completeness audit.

#### BA

| # | Audited fact | Proposed collection | Coverage |
|---:|---|---|---|
| 1 | Preliminary Q3 2024 company revenue: $17.8 billion. | `financial_facts` | Direct |
| 2 | Preliminary Q3 2024 GAAP loss per share: -$9.97. | `financial_facts` | Direct |
| 3 | Preliminary Q3 2024 operating cash flow: -$1.3 billion. | `financial_facts` | Direct |
| 4 | Cash and marketable securities at quarter-end: $10.5 billion. | `financial_facts` | Direct |
| 5 | Commercial Airplanes Q3 revenue: $7.4 billion. | `financial_facts` | Direct |
| 6 | Commercial Airplanes Q3 operating margin: -54.0%. | `financial_facts` | Direct |
| 7 | Commercial Airplanes pre-tax charges on 777X and 767: $3.0 billion. | `unusual_items` | Direct |
| 8 | 777-9 first delivery now anticipated in 2026. | `developments` | Direct |
| 9 | 777-8 freighter first delivery anticipated in 2028. | `developments` | Direct |
| 10 | Revised 777 schedule results in a $2.6 billion pre-tax charge. | `unusual_items` | Direct |
| 11 | 777 schedule reflects flight-testing delays, certification timing and anticipated IAM-related delays. | `developments` | Direct |
| 12 | Commercial Airplanes plans to end 767 freighter production. | `developments` | Direct |
| 13 | 767 program pre-tax charge: $0.4 billion, also reflecting IAM impacts. | `unusual_items` | Direct |
| 14 | From 2027, Boeing will produce only 767-2C aircraft for the KC-46A program. | `developments` | Direct |
| 15 | Defense, Space & Security Q3 revenue: $5.5 billion. | `financial_facts` | Direct |
| 16 | Defense, Space & Security Q3 operating margin: -43.1%. | `financial_facts` | Direct |
| 17 | Defense, Space & Security pre-tax charges: $2.0 billion. | `unusual_items` | Direct |
| 18 | T-7A pre-tax charge: $0.9 billion, due to higher estimated production-contract costs. | `unusual_items` | Direct |
| 19 | KC-46A pre-tax charge: $0.7 billion, reflecting the 767 decision and IAM impacts. | `unusual_items` | Direct |
| 20 | Defense results include unfavorable performance on other programs. | `developments` | Direct |
| 21 | Q3 results were affected by the IAM work stoppage. | `developments` | Direct |
| 22 | Preliminary results are subject to completion and may differ materially. | `risks_and_outlook` | Direct |

#### GOOGL

| # | Audited fact | Proposed collection | Coverage |
|---:|---|---|---|
| 1 | Q4 2025 consolidated revenue: $113,828 million. | `financial_facts` | Direct |
| 2 | Q4 2025 revenue growth: 18% year over year. | `financial_facts` | Direct |
| 3 | Q4 2025 constant-currency revenue growth: 17%. | `financial_facts` | Direct |
| 4 | Q4 2025 sequential revenue growth: 11%, from $102,346 million. | `financial_facts` | Direct |
| 5 | Full-year 2025 revenue: $402,836 million, up 15%, exceeding $400 billion. | `financial_facts` | Direct |
| 6 | Q4 2025 GAAP diluted EPS: $2.82. | `financial_facts` | Direct |
| 7 | Q4 2025 EPS increased 31% year over year. | `financial_facts` | Direct |
| 8 | Full-year 2025 GAAP diluted EPS: $10.81. | `financial_facts` | Direct |
| 9 | Q4 2025 net income: $34,455 million, up 30%. | `financial_facts` | Direct |
| 10 | Full-year 2025 net income: $132,170 million. | `financial_facts` | Direct |
| 11 | Q4 2025 operating income: $35,934 million. | `financial_facts` | Direct |
| 12 | Q4 2025 operating income increased 16%. | `financial_facts` | Direct |
| 13 | Full-year 2025 operating income: $129,039 million. | `financial_facts` | Direct |
| 14 | Q4 2025 GAAP gross margin: 59.79%, calculated from revenue and cost of revenues. | `calculated_metrics` | Calculation |
| 15 | Q4 2025 GAAP gross margin increased 1.89 percentage points year over year, calculated. | `calculated_metrics` | Calculation |
| 16 | Q4 2025 operating margin: 31.6%. | `financial_facts` | Direct |
| 17 | Q4 2025 operating margin decreased 0.54 percentage points year over year, calculated. | `calculated_metrics` | Calculation |
| 18 | Q4 2025 research and development expense: $18,572 million, versus $13,116 million. | `financial_facts` | Direct |
| 19 | Full-year 2025 other income: $29,787 million, versus $7,425 million. | `financial_facts` | Direct |
| 20 | Q4 2025 equity-securities gain of $2.3 billion increased diluted EPS by $0.15. | `unusual_items` | Direct |
| 21 | Q4 2025 Waymo employee compensation charge: $2.1 billion. | `unusual_items` | Direct |
| 22 | Q4 2025 operating cash flow: $52,402 million. | `financial_facts` | Direct |
| 23 | Q4 2025 purchases of property and equipment: $27,851 million. | `financial_facts` | Direct |
| 24 | Q4 2025 free cash flow: $24,551 million. | `financial_facts` | Direct |
| 25 | Full-year 2025 free cash flow: $73,266 million. | `financial_facts` | Direct |
| 26 | Cash, cash equivalents and marketable securities at December 31, 2025: $126,843 million. | `financial_facts` | Direct |
| 27 | Long-term debt at December 31, 2025: $46,547 million, versus $10,883 million. | `financial_facts` | Direct |
| 28 | November 2025 senior unsecured notes raised net proceeds of $24.8 billion. | `financial_facts` | Direct |
| 29 | Waymo announced a $16.0 billion investment round in February 2026, mostly funded by Alphabet. | `financial_facts` | Direct |
| 30 | Q4 2025 share repurchases: $5,499 million, versus $15,551 million. | `financial_facts` | Direct |
| 31 | Quarterly dividend declared: $0.21 per share. | `financial_facts` | Direct |
| 32 | Google Services Q4 revenue: $95,862 million. | `financial_facts` | Direct |
| 33 | Google Services Q4 revenue growth: 14%. | `financial_facts` | Direct |
| 34 | Google Search & other Q4 revenue: $63,073 million. | `financial_facts` | Direct |
| 35 | Google Search & other Q4 revenue growth: 17%. | `financial_facts` | Direct |
| 36 | YouTube ads Q4 revenue: $11,383 million. | `financial_facts` | Direct |
| 37 | YouTube ads Q4 revenue growth: 9%. | `financial_facts` | Direct |
| 38 | Google Network Q4 revenue declined to $7,828 million from $7,954 million. | `financial_facts` | Direct |
| 39 | Google subscriptions, platforms, and devices Q4 revenue: $13,578 million. | `financial_facts` | Direct |
| 40 | Google Cloud Q4 revenue: $17,664 million. | `financial_facts` | Direct |
| 41 | Google Cloud Q4 revenue growth: 48%. | `financial_facts` | Direct |
| 42 | Other Bets Q4 revenue: $370 million, versus $400 million. | `financial_facts` | Direct |
| 43 | Google Services Q4 operating income: $40,132 million. | `financial_facts` | Direct |
| 44 | Google Cloud Q4 operating income: $5,313 million. | `financial_facts` | Direct |
| 45 | Other Bets Q4 operating loss: $3,617 million, versus $1,174 million. | `financial_facts` | Direct |
| 46 | Alphabet-level activities Q4 loss: $5,894 million, primarily shared AI research and development. | `financial_facts` | Direct |
| 47 | Full-year 2025 YouTube revenue across ads and subscriptions exceeded $60 billion. | `financial_facts` | Direct |
| 48 | Google Cloud ended 2025 at an annual revenue run rate above $70 billion. | `financial_facts` | Direct |
| 49 | Q4 2025 US revenue: $55,444 million, up 17%. | `financial_facts` | Direct |
| 50 | Q4 2025 EMEA revenue: $33,056 million, up 17% reported and 12% in constant currency. | `financial_facts` | Direct |
| 51 | Q4 2025 APAC revenue: $18,527 million, up 22%. | `financial_facts` | Direct |
| 52 | Q4 2025 Other Americas revenue: $6,869 million, up 20%. | `financial_facts` | Direct |
| 53 | 2026 capital expenditure guidance: $175–$185 billion, to meet customer demand. | `guidance` | Direct |
| 54 | Google Cloud demand continued to increase, led by enterprise AI infrastructure and solutions and core GCP. | `developments` | Direct |
| 55 | Gemini 3 was launched. | `developments` | Direct |
| 56 | First-party models process over 10 billion tokens per minute through direct customer API use. | `financial_facts; developments` | Direct |
| 57 | Gemini App exceeded 750 million monthly active users. | `financial_facts; developments` | Direct |
| 58 | Search usage reached its highest level, with AI driving expansion. | `developments` | Direct |
| 59 | Paid subscriptions exceeded 325 million. | `financial_facts; developments` | Direct |

#### LHX

| # | Audited fact | Proposed collection | Coverage |
|---:|---|---|---|
| 1 | Q3 2024 company revenue: $5,292 million. | `financial_facts` | Direct |
| 2 | Q3 2024 revenue grew 8% year over year. | `financial_facts` | Direct |
| 3 | Q3 2024 organic revenue growth: 5%. | `financial_facts` | Direct |
| 4 | Q3 2024 GAAP diluted EPS: $2.10. | `financial_facts` | Direct |
| 5 | Q3 2024 non-GAAP diluted EPS: $3.34. | `financial_facts` | Direct |
| 6 | Q3 2024 pension-adjusted non-GAAP diluted EPS: $2.94. | `financial_facts` | Direct |
| 7 | Q3 2024 net income attributable to L3Harris: $400 million. | `financial_facts` | Direct |
| 8 | Q3 2024 operating income: $495 million, up 3%. | `financial_facts` | Direct |
| 9 | Q3 2024 adjusted segment operating income: $833 million, up 13%. | `financial_facts` | Direct |
| 10 | Q3 2024 GAAP operating margin: 9.4%. | `financial_facts` | Direct |
| 11 | Q3 2024 GAAP operating margin decreased 30 basis points. | `financial_facts` | Direct |
| 12 | Q3 2024 consolidated adjusted segment operating margin: 15.7%. | `financial_facts` | Direct |
| 13 | Q3 2024 adjusted segment operating margin increased 70 basis points. | `financial_facts` | Direct |
| 14 | Q3 2024 cost of revenue: $3,873 million, from which gross margin could be calculated with revenue. | `financial_facts; calculated_metrics` | Calculation |
| 15 | Q3 2024 operating cash flow: $780 million, up 44%. | `financial_facts` | Direct |
| 16 | Q3 2024 free cash flow: $702 million. | `financial_facts` | Direct |
| 17 | Q3 2024 adjusted free cash flow: $728 million, up 18%. | `financial_facts` | Direct |
| 18 | Cash and cash equivalents at September 27, 2024: $539 million. | `financial_facts` | Direct |
| 19 | Short-term debt at September 27, 2024: $1,177 million. | `financial_facts` | Direct |
| 20 | Current portion of long-term debt at September 27, 2024: $640 million. | `financial_facts` | Direct |
| 21 | Non-current long-term debt at September 27, 2024: $11,093 million. | `financial_facts` | Direct |
| 22 | Q3 2024 net interest expense: $166 million, partially offsetting EPS growth. | `financial_facts` | Direct |
| 23 | Year-to-date Q3 2024 revenue: $15,802 million, up 12%. | `financial_facts` | Direct |
| 24 | SAS Q3 revenue: $1,683 million. | `financial_facts` | Direct |
| 25 | SAS Q3 revenue was flat year over year. | `financial_facts` | Direct |
| 26 | SAS Q3 operating income: $195 million. | `financial_facts` | Direct |
| 27 | SAS Q3 operating margin: 11.6%, down 90 basis points. | `financial_facts` | Direct |
| 28 | IMS Q3 revenue: $1,671 million. | `financial_facts` | Direct |
| 29 | IMS Q3 revenue grew 7%. | `financial_facts` | Direct |
| 30 | IMS Q3 operating income: $204 million. | `financial_facts` | Direct |
| 31 | IMS Q3 operating margin: 12.2%, up 30 basis points. | `financial_facts` | Direct |
| 32 | CS Q3 revenue: $1,382 million. | `financial_facts` | Direct |
| 33 | CS Q3 revenue grew 10%. | `financial_facts` | Direct |
| 34 | CS Q3 operating income: $359 million. | `financial_facts` | Direct |
| 35 | CS Q3 operating margin: 26.0%, up 350 basis points. | `financial_facts` | Direct |
| 36 | Aerojet Rocketdyne Q3 revenue: $596 million. | `financial_facts` | Direct |
| 37 | Aerojet Rocketdyne Q3 revenue grew 31%. | `financial_facts` | Direct |
| 38 | Aerojet Rocketdyne Q3 operating income: $75 million. | `financial_facts` | Direct |
| 39 | Aerojet Rocketdyne Q3 operating margin: 12.6%, up 60 basis points. | `financial_facts` | Direct |
| 40 | Q3 corporate unallocated operating loss: $338 million, versus $256 million. | `financial_facts` | Direct |
| 41 | 2024 revenue guidance: $21.1–$21.3 billion. | `guidance` | Direct |
| 42 | 2024 revenue guidance increased from $21.0–$21.3 billion. | `guidance` | Direct |
| 43 | 2024 non-GAAP diluted EPS guidance: $12.95–$13.15. | `guidance` | Direct |
| 44 | 2024 non-GAAP diluted EPS guidance increased from $12.85–$13.15. | `guidance` | Direct |
| 45 | 2024 adjusted segment operating margin guidance increased to approximately 15.5% from 15.2%–15.4%. | `guidance` | Direct |
| 46 | 2024 adjusted free cash flow guidance: approximately $2.2 billion. | `guidance` | Direct |
| 47 | 2024 SAS revenue guidance: approximately $7,000 million. | `guidance` | Direct |
| 48 | 2024 SAS operating margin guidance: low 12%. | `guidance` | Direct |
| 49 | 2024 IMS revenue guidance increased to $6,600–$6,700 million from $6,500–$6,700 million. | `guidance` | Direct |
| 50 | 2024 IMS operating margin guidance moved to mid-high 11% from mid 11%. | `guidance; interpretations` | Interpretation |
| 51 | 2024 CS revenue guidance changed to approximately $5,400 million from $5,300–$5,400 million. | `guidance; interpretations` | Interpretation |
| 52 | 2024 CS operating margin guidance moved to mid-high 24% from mid 24%. | `guidance; interpretations` | Interpretation |
| 53 | 2024 Aerojet Rocketdyne revenue guidance: $2,400–$2,500 million. | `guidance` | Direct |
| 54 | 2024 Aerojet Rocketdyne operating margin guidance moved to mid 12% from high 11%. | `guidance; interpretations` | Interpretation |
| 55 | 2024 capital expenditure guidance: approximately 2% of sales. | `guidance` | Direct |
| 56 | 2026 segment operating margin target: at least 16%. | `guidance` | Direct |
| 57 | 2024 LHX NeXt cost-savings target raised from $400 million to at least $600 million. | `guidance; developments` | Direct |
| 58 | Overall $1 billion cost-savings target expected a year early. | `developments` | Direct |
| 59 | Q3 2024 significant and non-recurring items totaled $305 million. | `unusual_items` | Direct |
| 60 | Q3 2024 acquisition-related amortization and inventory fair-value costs: $210 million. | `unusual_items` | Direct |
| 61 | Q3 2024 merger, acquisition and divestiture expenses: $25 million. | `unusual_items` | Direct |
| 62 | Q3 2024 divestiture-related losses and impairments: $29 million. | `unusual_items` | Direct |
| 63 | Q3 2024 LHX NeXt implementation costs: $41 million. | `unusual_items` | Direct |
| 64 | LHX NeXt implementation is expected to continue through 2025. | `developments` | Direct |
| 65 | Q3 2024 total orders: $7.2 billion. | `financial_facts; developments` | Direct |
| 66 | Q3 2024 book-to-bill: 1.4x. | `financial_facts; developments` | Direct |
| 67 | Aerojet Rocketdyne acquisition contributed to Q3 revenue growth. | `developments` | Direct |
| 68 | Robust demand for resilient communications products and night vision devices drove organic growth. | `developments` | Direct |
| 69 | Software-defined tactical radio growth was especially strong internationally, particularly among NATO countries. | `developments` | Direct |
| 70 | IMS growth came from aircraft missionization, space and munitions electronics, and Commercial Aviation. | `developments` | Direct |
| 71 | SAS organic revenue grew 2%, driven by classified Intel and Cyber programs and FAA networks. | `developments` | Direct |
| 72 | Lower F-35-related volumes as TR-3 development ramped down partly offset SAS organic growth. | `developments` | Direct |
| 73 | Challenges on classified space development programs affected SAS results. | `developments` | Direct |
| 74 | Commercial Aviation Solutions divestiture remained pending; an increased valuation allowance reduced GAAP operating margin. | `developments; unusual_items` | Direct |
| 75 | Unfavorable aircraft missionization mix partly offset IMS margin improvement. | `developments` | Direct |

#### MRVL

| # | Audited fact | Proposed collection | Coverage |
|---:|---|---|---|
| 1 | Q1 fiscal 2026 revenue guidance: approximately $1.875 billion, plus or minus 2%. | `guidance` | Direct |
| 2 | Marvell reaffirmed the midpoint provided on March 5, 2025. | `guidance` | Direct |
| 3 | Revenue guidance range narrowed from plus or minus 5% to plus or minus 2%. | `guidance` | Direct |
| 4 | Investor Day postponed from June 10, 2025 to a future date in 2026 because of macroeconomic uncertainty. | `risks_and_outlook` | Direct |
| 5 | Management reported continued progress in custom AI silicon and expanded opportunities since the previous AI Day. | `developments` | Direct |

#### SMCI

| # | Audited fact | Proposed collection | Coverage |
|---:|---|---|---|
| 1 | Preliminary Q3 fiscal 2026 net sales: $10,243,014 thousand. | `financial_facts` | Direct |
| 2 | Q3 fiscal 2026 net sales rose from $4.6 billion a year earlier and fell from $12.7 billion in Q2. | `financial_facts` | Direct |
| 3 | Nine-month fiscal 2026 net sales: $27,943,295 thousand. | `financial_facts` | Direct |
| 4 | Q3 fiscal 2026 GAAP diluted EPS: $0.72. | `financial_facts` | Direct |
| 5 | Q3 fiscal 2026 non-GAAP diluted EPS: $0.84. | `financial_facts` | Direct |
| 6 | Nine-month fiscal 2026 GAAP diluted EPS: $1.59. | `financial_facts` | Direct |
| 7 | Nine-month fiscal 2026 non-GAAP diluted EPS: $1.89. | `financial_facts` | Direct |
| 8 | Q3 fiscal 2026 GAAP net income: $483,387 thousand. | `financial_facts` | Direct |
| 9 | Q3 fiscal 2026 non-GAAP diluted net income: $598,496 thousand. | `financial_facts` | Direct |
| 10 | Q3 fiscal 2026 operating income: $625,868 thousand. | `financial_facts` | Direct |
| 11 | Q3 fiscal 2026 GAAP gross margin: 9.9%. | `financial_facts` | Direct |
| 12 | Q3 fiscal 2026 GAAP gross margin increased 0.3 percentage points year over year, calculated. | `calculated_metrics` | Calculation |
| 13 | Q3 fiscal 2026 GAAP gross margin increased 3.6 percentage points sequentially, calculated. | `calculated_metrics` | Calculation |
| 14 | Q3 fiscal 2026 non-GAAP gross margin: 10.1%. | `financial_facts` | Direct |
| 15 | Q3 fiscal 2026 non-GAAP gross margin increased 0.4 percentage points year over year, calculated. | `calculated_metrics` | Calculation |
| 16 | Q3 fiscal 2026 GAAP operating margin: 6.11%, calculated. | `calculated_metrics` | Calculation |
| 17 | Q3 fiscal 2026 GAAP operating margin improved year over year; prior-year operating income was $146,780 thousand on sales of $4,599,913 thousand. | `calculated_metrics` | Calculation |
| 18 | Q3 fiscal 2026 non-GAAP operating profitability can be derived from non-GAAP gross profit of $1,030,202 thousand and non-GAAP operating expenses of $278,400 thousand. | `calculated_metrics` | Calculation |
| 19 | Nine-month fiscal 2026 GAAP gross margin: 8.2%, versus 11.6%. | `financial_facts` | Direct |
| 20 | Nine-month fiscal 2026 non-GAAP gross margin: 8.3%, versus 11.7%. | `financial_facts` | Direct |
| 21 | Q3 fiscal 2026 adjusted EBITDA: $814,296 thousand, or 7.9% of sales. | `financial_facts` | Direct |
| 22 | Q3 fiscal 2026 operating cash flow: -$6.6 billion. | `financial_facts` | Direct |
| 23 | Q3 fiscal 2026 capital expenditures and investments: $97 million. | `financial_facts` | Direct |
| 24 | Nine-month fiscal 2026 operating cash flow: -$7,556,847 thousand, versus +$795,911 thousand. | `financial_facts` | Direct |
| 25 | Nine-month fiscal 2026 receivables absorbed $6,209,831 thousand of cash. | `financial_facts` | Direct |
| 26 | Nine-month fiscal 2026 inventories absorbed $6,669,560 thousand of cash. | `financial_facts` | Direct |
| 27 | Cash and cash equivalents at March 31, 2026: $1,290,324 thousand, versus $5,169,911 thousand at June 30, 2025. | `financial_facts` | Direct |
| 28 | Total bank debt and convertible notes at March 31, 2026: $8.8 billion. | `financial_facts` | Direct |
| 29 | Lines of credit and current term loans at March 31, 2026: $2,095,069 thousand, versus $75,060 thousand. | `financial_facts` | Direct |
| 30 | Non-current term loans at March 31, 2026: $2,018,675 thousand, versus $37,415 thousand. | `financial_facts` | Direct |
| 31 | Nine-month fiscal 2026 proceeds from lines of credit and term loans: $4,235,265 thousand. | `financial_facts` | Direct |
| 32 | Accounts receivable at March 31, 2026: $8,413,396 thousand, versus $2,203,942 thousand. | `financial_facts` | Direct |
| 33 | Inventories at March 31, 2026: $11,103,376 thousand, versus $4,680,375 thousand. | `financial_facts` | Direct |
| 34 | Q3 fiscal 2026 interest expense: $64,483 thousand, versus $13,402 thousand. | `financial_facts` | Direct |
| 35 | Nine-month fiscal 2026 inventory write-downs: $239,255 thousand, versus $159,050 thousand. | `unusual_items` | Direct |
| 36 | Nine-month fiscal 2026 impairment loss: $13,747 thousand. | `unusual_items` | Direct |
| 37 | Q4 fiscal 2026 net sales guidance: $11.0–$12.5 billion. | `guidance` | Direct |
| 38 | Q4 fiscal 2026 GAAP diluted EPS guidance: $0.53–$0.67. | `guidance` | Direct |
| 39 | Q4 fiscal 2026 non-GAAP diluted EPS guidance: $0.65–$0.79. | `guidance` | Direct |
| 40 | Full-year fiscal 2026 net sales guidance: $38.9–$40.4 billion. | `guidance` | Direct |
| 41 | Full-year fiscal 2026 guidance was described as updated, without a previous range or direction. | `guidance` | Direct |
| 42 | Q4 EPS guidance assumes tax rates of approximately 19.4% GAAP and 20.4% non-GAAP. | `guidance` | Direct |
| 43 | Q4 GAAP EPS guidance includes approximately $95 million of expected stock-based compensation. | `guidance` | Direct |
| 44 | Management reported massive demand across AI and enterprise verticals. | `developments` | Direct |
| 45 | DCBBS business was growing rapidly. | `developments` | Direct |
| 46 | Management said Supermicro's transformation into a total datacenter infrastructure provider was accelerating. | `risks_and_outlook` | Direct |
| 47 | Supermicro added new US manufacturing facilities in Silicon Valley. | `developments` | Direct |
| 48 | The Board's independent review of export-control issues could affect forecasts, current results and prior periods. | `risks_and_outlook` | Direct |
| 49 | All reported results are preliminary because closing procedures are incomplete; the independent auditor had not reviewed them. | `risks_and_outlook` | Direct |
