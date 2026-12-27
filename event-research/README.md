# Event research

Paper research system for event-driven equity ideas. It does not send orders, and it does not ask a language model for BUY or SELL.

The first version watches a fixed semiconductor, AI-infrastructure, industrial, and defense universe. Biotech is excluded.

## What each part does

| Part | Job |
| --- | --- |
| Ingestion | Pull SEC filings with every EX-99 exhibit, chosen by the SEC's own document type |
| Identity | Group filings that describe one underlying event, and link related events (`identity.py`) |
| Timing | Announcement, SEC acceptance, SEC release and pipeline availability, all in UTC (`timing.py`) |
| Fundamentals | Revenue, EPS, margins, guidance and orders read from the press release (`fundamentals.py`) |
| Extraction | Turn filing text into a structured event: company, catalyst, novelty, tone, quoted evidence |
| Relationships | Map suppliers, customers, and competitors that were already on the graph on the event date |
| Statistics | Measure how similar past earnings filings moved versus SPY |
| Inference | Company and week clustering, block bootstrap, forward-only validation (`inference.py`) |
| Expected returns | Walk-forward ridge regression and a Bayesian linear model |
| Probability | Posterior probability that the trade clears its round-trip cost |
| Regime | SPY trend versus its 60-day average, and 20-day volatility versus its recent median |
| Comparison | Rule, regression, Bayesian, and gradient-boosting strategies on the same events |
| Risk | Drop names that are illiquid, already repriced, or too expensive to trade |
| Ranking | Order the remaining research candidates and write entry, invalidation, and exit rules |

If `OPENAI_API_KEY` is set, the extractor may use a model to fill the same structured fields. The model is not allowed to return a trade.

## Run

```bash
cd "/Users/bonnieji/Desktop/quant research/event-research"
python3 -m venv .venv
source .venv/bin/activate
pip install pandas numpy yfinance requests beautifulsoup4 scikit-learn
python run.py scan
python run.py events
python run.py grade
python run.py evaluate
python run.py model
python run.py compare
python run.py serve
python -m unittest
```

Then open http://127.0.0.1:8765/web/

- `scan` looks at 8-K filings from the last 15 days. Annual and quarterly reports are ignored, because their risk-factor language is not a new event. It records the first time it sees each filing in `data/first_seen.csv`. Keep that file: it is the only real evidence of when information reached this pipeline.
- `events` writes the event table to `out/events.csv` and every merge decision to `out/event_merges.csv`.
- `grade` compares the extracted numbers with the XBRL data in the later 10-Q. XBRL is never used as a feature.
- `evaluate` measures 5-day and 20-day abnormal returns after past earnings events.
- `model` fits the Method A regression and runs the forward-only validation.
- `compare` runs four paper strategies on the same events. Entry is the open after the decision, exit is the close five sessions later, and the same volume-based cost is charged on both sides.

These studies use today's ticker list and Yahoo prices, so they are not point-in-time backtests and they do not include delisted companies.

## Rules for events

**Identity.** Two filings are one event only if they share the issuer, the fiscal period and the stage. Closeness in time is never enough. Preliminary results and the final results that follow are two linked events. An 8-K/A joins its original. Undecided pairs are kept and flagged `needs_review`.

**Timing.** `available_at` drives every trading rule. For past filings it is the SEC release time plus an assumed 15 minutes, marked `assumed`. For filings seen live it is the recorded time, marked `observed`.

| Available | Entry | Reaction session |
| --- | --- | --- |
| Before the open | That day's open | That day |
| During the session | Next open, because daily bars have no intraday price | That day, if 30 minutes remain |
| After the close | Next open | Next session |

An event is `stale` when a full session had already traded on the news before the filing existed. Stale events stay in the table and are left out of the studies.

**Economics.** `economic_label` combines the signs of the top line, guidance and operating margin. It describes the announcement, not the expected return.

## Analyst consensus

SEC filings do not contain analyst estimates, so `revenue_surprise_pct`, `eps_surprise_pct` and `guidance_surprise_pct` are empty. To fill them, add `data/consensus.csv` with columns `ticker, period_end, metric, estimate, as_of, source`. `metric` is `revenue`, `eps` or `next_quarter_revenue`, and revenue is in dollars. Estimates dated on or after the announcement day are ignored. Until then, `revenue_vs_own_guidance_pct` compares results with the company's own earlier guidance.

## Limits

- News, earnings-call audio, and paid point-in-time databases are not connected yet.
- The clock time of the press release is not in the filing. Only its date is known.
- Guidance direction is found only where the company states it or gives a comparable range. "Not stated" does not mean unchanged.
- The relationship file is a starter map, not a complete supply chain.
- Yahoo prices are adjusted and survivorship-biased.
- A candidate is a research note, not an order.
