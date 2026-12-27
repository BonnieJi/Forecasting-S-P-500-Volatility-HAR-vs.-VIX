"""Historical earnings-filing reactions. Entry is the next open after acceptance."""
import numpy as np
import pandas as pd

from eventkit import market, sec


def earnings_events(universe, start="2024-01-01", end="2026-09-30"):
    rows = []
    for rec in universe.itertuples(index=False):
        for filing in sec.recent_filings(rec.cik, forms=("8-K",)):
            if "2.02" not in str(filing["items"]):
                continue
            if not (start <= filing["filing_date"] <= end):
                continue
            filing["ticker"] = rec.ticker
            rows.append(filing)
    return pd.DataFrame(rows)


def measure(events, prices, horizons=(5, 20)):
    spy = market.panel(prices, "SPY")
    rows = []
    for ev in events.itertuples(index=False):
        accepted = pd.Timestamp(ev.accepted_at)
        entry = market.next_session(spy.index, accepted)
        row = {"ticker": ev.ticker, "accepted_at": ev.accepted_at, "entry": None if entry is None else str(entry.date())}
        for h in horizons:
            row[f"abn_{h}"] = market.abnormal(prices, ev.ticker, entry, h)
        rows.append(row)
    return pd.DataFrame(rows)


def summarize(measured, horizon=5):
    col = f"abn_{horizon}"
    x = measured[col].dropna()
    if x.empty:
        return {"n": 0}
    return {
        "n": int(len(x)),
        "horizon": horizon,
        "median_abnormal": float(x.median()),
        "median_abs_abnormal": float(x.abs().median()),
        "share_positive": float((x > 0).mean()),
        "mean_abnormal": float(x.mean()),
    }


def prior_move(summary):
    """Typical absolute 5-day abnormal move after an earnings filing."""
    if not summary or summary.get("n", 0) < 8:
        return 0.03
    return float(summary["median_abs_abnormal"])
