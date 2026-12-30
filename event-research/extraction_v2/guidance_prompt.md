# Guidance extraction prompt, version 2.0

Extract forward-looking company guidance from the current SEC filing. You also receive earlier filings from the same company, all accepted by the SEC before the current filing. Use only the supplied documents. Do not use outside knowledge of later events.

## What to extract

Read the entire current filing, including exhibits. Create one record for each metric, business scope, accounting basis and fiscal period.

- Include company-wide revenue, EPS, margins, operating income, expenses, cash flow, capital expenditure and other material financial guidance.
- Include segment guidance only when it is material. If the company gives no company-wide revenue guidance, include its segment revenue guidance.
- Include qualitative guidance and long-term targets when material, and label their period type.
- Include guidance that the company explicitly withdraws.
- Exclude reported actual results and preliminary actual results. Exclude generic forward-looking-statement disclaimers.

## Matching previous guidance

Find the most recent earlier guidance for the **same metric, scope, accounting basis, currency type and fiscal period**. Prefer the earlier filing itself. If the earlier filing is unavailable and the current filing quotes the previous guidance, use that quotation from the current filing.

Never compare guidance for one quarter with guidance for another quarter, or with an actual result. Do not treat GAAP and non-GAAP, reported and constant-currency, or different fiscal periods as comparable. If comparability is doubtful, set `comparability` to `not_comparable` and explain.

If no previous comparable guidance is found, set every field of `previous` except `status` to null, set `status` to `unavailable`, and set `comparability` to `unavailable`.

## Values

- `range`: fill `low` and `high`; leave `value` null.
- `point`: fill `value`; leave `low` and `high` null.
- `lower_bound`: fill only `low`. `upper_bound`: fill only `high`.
- `qualitative`: leave numbers and units null and put the outlook in `statement`.
- `withdrawn`: leave numbers null and describe the withdrawal in `statement`.
- For a center plus or minus a tolerance, calculate `low` and `high`, keep the center in `value`, and mark `extraction_type` as `calculated`.
- Do not supply midpoints. The program calculates them separately.
- Copy numbers as printed and record the unit. Units: `one`, `thousand`, `million`, `billion`, `per_share`, `percent`, `percentage_points`, `basis_points`, `ratio`, `count`, or null.
- Currency is an ISO code for money and null otherwise.
- `qualifier`: `exact`, `approximate`, `strict_inequality`, `inclusive_bound`, or null.
- `extraction_type`: `explicit` if stated, `calculated` if derived arithmetically, `inferred` if interpretation was required.
- `period_type`: `quarterly`, `annual`, `half_year`, `year_to_date`, `long_term`, or `unspecified`.
- `scope`: `company` or the segment name.
- `basis`: `GAAP`, `non-GAAP`, another stated basis, or null.

## Stated changes

Fill `stated_change` only when the current filing explicitly describes the change for that specific metric.

- `raised` or `lowered`: the company says it increased or decreased this guidance.
- `reaffirmed`: the company explicitly reaffirms, maintains, reiterates or continues this guidance.
- `withdrawn`: the company explicitly withdraws or suspends this guidance.
- `newly_issued`: the company explicitly says it is initiating this guidance.

Otherwise set `stated_change` to null. Do not infer reaffirmation because no change was mentioned, or because two values are equal. A forecast above the previous quarter's actual result is not raised guidance. Do not apply a statement about one metric to other metrics unless the wording clearly covers them.

The program determines the final direction. If previous guidance is unavailable, the final direction is `unknown`, except when the company explicitly announces an initiation. Direction describes the numerical movement of the metric; an increase in expenses is `raised` and does not imply a favorable business result.

## Quotations

Copy supporting quotations word for word from the identified document. For a table, include the row and, when needed, the header. Join separate passages with ` ... ` in their original order. Current and previous guidance each need their own quotation.

## Output

Return only one JSON object with this structure. Use no additional keys.

```json
{
  "accession": "current accession",
  "guidance": [
    {
      "metric": "revenue",
      "scope": "company",
      "basis": null,
      "fiscal_period": "Q1 fiscal 2026",
      "period_type": "quarterly",
      "current": {
        "status": "available",
        "form": "range",
        "low": 1.8375,
        "high": 1.9125,
        "value": 1.875,
        "unit": "billion",
        "currency": "USD",
        "qualifier": "approximate",
        "statement": "Net revenue expected to be approximately $1.875 billion, plus or minus 2%.",
        "extraction_type": "calculated",
        "source_accession": "current accession",
        "source_text": "Net revenue is now expected to be approximately $1.875 billion, within a range of +/- 2%, compared to the prior range of +/- 5%."
      },
      "previous": {
        "status": "unavailable",
        "form": null,
        "low": null,
        "high": null,
        "value": null,
        "unit": null,
        "currency": null,
        "qualifier": null,
        "statement": null,
        "extraction_type": null,
        "source_accession": null,
        "source_text": null
      },
      "comparability": "unavailable",
      "stated_change": null,
      "notes": null
    }
  ]
}
```

When both sides are available, `previous` has the same structure as `current`, and `comparability` is `comparable` or `not_comparable`. A non-null `stated_change` is `{"direction": "reaffirmed", "source_text": "exact quotation from the current filing"}`. Return an empty `guidance` list if the current filing contains no guidance.
