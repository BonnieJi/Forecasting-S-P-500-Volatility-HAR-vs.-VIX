"""Historical earnings reactions. Entry is the first open after the event was available."""
import numpy as np
import pandas as pd

from eventkit import events as eventmod
from eventkit import inference, market


def earnings_events(universe, prices, start="2024-01-01", end="2026-09-30"):
    """Deduplicated earnings events, one row per underlying announcement."""
    sessions = market.panel(prices, "SPY").index
    frame, _ = eventmod.build(universe, sessions, start, end)
    return frame


def measure(events, prices, horizons=(5, 20)):
    rows = []
    for ev in events.itertuples(index=False):
        entry = None if pd.isna(ev.entry_session) else ev.entry_session
        row = {
            "event_id": ev.event_id,
            "ticker": ev.ticker,
            "stage": ev.stage,
            "available_at": ev.available_at,
            "session_bucket": ev.session_bucket,
            "stale": ev.stale,
            "economic_label": ev.economic_label,
            "entry": None if entry is None else str(entry.date()),
        }
        for h in horizons:
            row[f"abn_{h}"] = market.abnormal(prices, ev.ticker, entry, h)
        rows.append(row)
    return pd.DataFrame(rows)


def summarize(measured, horizon=5):
    col = f"abn_{horizon}"
    # Stale events were already priced before the filing, so they are not reactions.
    kept = measured[~measured["stale"] & measured[col].notna()]
    x = kept[col]
    if x.empty:
        return {"n": 0}
    return {
        "n": int(len(x)),
        "horizon": horizon,
        "median_abnormal": float(x.median()),
        "median_abs_abnormal": float(x.abs().median()),
        "share_positive": float((x > 0).mean()),
        "mean_abnormal": float(x.mean()),
        "inference": inference.summarize(x, kept["ticker"], kept["entry"]),
    }


def by_label(measured, horizon=5):
    """Later abnormal return by economic label. A description, not a trading rule."""
    col = f"abn_{horizon}"
    kept = measured[~measured["stale"] & measured[col].notna()]
    return {
        name: inference.summarize(group[col], group["ticker"], group["entry"])
        for name, group in kept.groupby("economic_label")
    }


def prior_move(summary):
    """Typical absolute 5-day abnormal move after an earnings filing."""
    if not summary or summary.get("n", 0) < 8:
        return 0.03
    return float(summary["median_abs_abnormal"])
