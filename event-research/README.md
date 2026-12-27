# Event research

Paper research system for event-driven equity ideas. It does not send orders, and it does not ask a language model for BUY or SELL.

The first version watches a fixed semiconductor, AI-infrastructure, industrial, and defense universe. Biotech is excluded.

## What each part does

| Part | Job |
| --- | --- |
| Ingestion | Pull recent SEC filings and the earnings exhibits attached to them |
| Extraction | Turn filing text into a structured event: company, catalyst, novelty, tone, quoted evidence |
| Relationships | Map suppliers, customers, and competitors that were already on the graph on the event date |
| Statistics | Measure how similar past earnings filings moved versus SPY |
| Expected returns | Walk-forward ridge regression and a Bayesian linear model |
| Probability | Posterior probability that the trade clears its round-trip cost |
| Regime | SPY trend versus its 60-day average, and 20-day volatility versus its recent median |
| Comparison | Rule, regression, Bayesian, and gradient-boosting strategies on the same events |
| Risk | Drop names that are illiquid, already repriced, or too expensive to trade |
| Ranking | Order the remaining research candidates and write entry, invalidation, and exit rules |

If `OPENAI_API_KEY` is set, the extractor may use a model to fill the same structured fields. The model is not allowed to return a trade.

## Run

```bash
cd /Users/bonnieji/Desktop/event-research
python3 -m venv .venv
source .venv/bin/activate
pip install pandas numpy yfinance requests beautifulsoup4 scikit-learn
python run.py scan
python run.py evaluate
python run.py model
python run.py compare
python run.py serve
```

Then open http://127.0.0.1:8765/web/

`scan` looks at 8-K filings from the last 15 days. Annual and quarterly reports are ignored, because their risk-factor language is not a new event. `evaluate` measures 5-day and 20-day abnormal returns after past earnings 8-Ks. `model` fits the Method A regression for the subsequent 5-day abnormal return. `compare` runs four paper strategies on the same earnings events. Each decision is made at the close of the first session after the filing, using only events whose exit was already known. Entry is the next open, exit is the close five sessions later, and the same volume-based cost is charged on both sides. These studies use today's ticker list and Yahoo prices, so they are not point-in-time backtests and they do not include delisted companies.

## Limits

- News, earnings-call audio, and paid point-in-time databases are not connected yet.
- The relationship file is a starter map, not a complete supply chain.
- Yahoo prices are adjusted and survivorship-biased.
- A candidate is a research note, not an order.
