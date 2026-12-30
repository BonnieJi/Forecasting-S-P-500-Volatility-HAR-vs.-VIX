# Qualitative extraction prompt, version 2.0

Extract material qualitative business information from the current SEC filing and its exhibits. Read the filing from beginning to end. You also receive earlier filings from the same company that the SEC accepted before the current filing. Use only the supplied documents.

## Categories

- `demand_acceleration_or_deterioration`: changes in customer demand, including acceleration, slowdown, delays or cancellations of demand.
- `customer_orders_and_cancellations`: new orders, awards, contracts, cancellations and book-to-bill.
- `backlog_changes`: backlog and remaining performance obligations, including changes.
- `pricing_and_competitive_pressure`: pricing, discounting, competition and market share.
- `operational_constraints`: strikes, production problems, delays, certification issues and other operating limitations.
- `supply_chain_developments`: suppliers, shortages, inventories, logistics and input availability.
- `capacity_and_utilization`: capacity additions, utilization, expansion and closures.
- `management_outlook`: management's expectations about future business conditions.
- `material_risks`: specific legal, regulatory, financial, liquidity, accounting or other material risks.
- `changes_in_business_conditions`: acquisitions, divestitures, restructuring, tariffs, macroeconomic changes and other changes in the business environment.

Extract each distinct material fact once, under its most specific category. Omit generic legal disclaimers and routine boilerplate. Include a specific risk even if it appears inside a forward-looking-statements section.

## Required fields

- `statement`: one concise factual statement. Do not add information absent from the source.
- `source_text`: a word-for-word quotation from the current filing supporting the statement. Join passages with ` ... ` only when necessary, preserving their order.
- `extraction_type`: `explicit` when the source directly states the fact; `inferred` when the statement requires interpretation.
- `period`: the period described by the filing, or `unspecified`.
- `direction`: the implication for the company's business, based on the disclosed fact: `positive`, `negative`, `mixed`, or `unclear`. This is not a prediction of stock returns. Use `unclear` when the implication is ambiguous.
- `novelty`:
  - `new`: the fact describes a development or period-specific disclosure, and comparison with the supplied earlier filings shows that it was not previously disclosed. Explain the comparison.
  - `repeated`: an earlier filing disclosed substantially the same fact.
  - `updated`: an earlier filing disclosed the same subject and the current filing materially changes it.
  - `unknown`: earlier disclosures are missing or insufficient to decide.
  - For `repeated` and `updated`, provide the earlier accession and a supporting quotation. Absence from the supplied filings does not prove that the information was never published elsewhere; state the scope of the comparison in `explanation`.
- `confidence`: confidence that the extracted statement, period and direction accurately represent the source. It is not a probability of a stock movement and is not a calibrated probability.
  - `high`: the current filing directly and unambiguously states the fact, and the statement, period and direction require no interpretation.
  - `medium`: the main fact is supported, but one element requires interpretation, the direction is ambiguous, or the period is unclear.
  - `low`: the wording is vague, conflicting or only indirectly supports the statement.
  - Give a short reason. Never assign `high` to an inferred fact.

## Output

Return only one JSON object:

```json
{
  "accession": "current accession",
  "qualitative": [
    {
      "category": "operational_constraints",
      "statement": "A work stoppage affected third-quarter results.",
      "source_text": "exact quotation",
      "extraction_type": "explicit",
      "period": "third quarter of 2024",
      "direction": "negative",
      "novelty": {
        "status": "unknown",
        "previous_accession": null,
        "previous_source_text": null,
        "explanation": "No earlier disclosures were supplied."
      },
      "confidence": {
        "level": "high",
        "reason": "The filing directly states the effect and the period."
      }
    }
  ]
}
```

Return an empty list if there are no material qualitative facts.
