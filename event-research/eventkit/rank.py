"""Turn propagated exposures into research candidates. No order is sent."""
import numpy as np
import pandas as pd

from eventkit import market, timing

HOP_DECAY = {0: 1.0, 1: 0.55, 2: 0.30}
MIN_ADV = 20_000_000
HORIZON = 10


def shrink(hit_rate, n, prior=0.5, strength=20):
    if n <= 0 or not np.isfinite(hit_rate):
        return prior
    return (n * hit_rate + strength * prior) / (n + strength)


def assess(exposure, event, prices, summary, asof):
    ticker = exposure["ticker"]
    liq = market.liquidity(prices, ticker, asof)
    spy = market.panel(prices, "SPY")
    # Repricing is measured from when the public had it. Entry waits until we had it.
    public_open = timing.next_open(spy.index, event["sec_public_at"])
    entry = timing.next_open(spy.index, event["available_at"])
    moved = market.realized_since(prices, ticker, public_open) if public_open is not None else np.nan
    typical = float(summary.get("median_abs_abnormal") or 0.03)
    expected = exposure["direction"] * typical * HOP_DECAY.get(exposure["hop"], 0.2)
    cost = market.cost_bps(liq["adv"]) / 10000
    reasons = []
    if exposure["direction"] == 0:
        reasons.append("tone is mixed, so direction is unset")
    if not np.isfinite(liq["adv"]) or liq["adv"] < MIN_ADV:
        reasons.append("20-day dollar volume is below $20 million")
    if np.isfinite(moved) and exposure["direction"] != 0:
        captured = moved * exposure["direction"]
        if captured > abs(expected):
            reasons.append("already repriced in the hypothesized direction")
        if captured < -0.5 * abs(expected):
            reasons.append("price has already moved against the hypothesis")
    if abs(expected) <= cost * 2:
        reasons.append("expected move does not clear twice the cost estimate")
    n = int(summary.get("n") or 0)
    hit = summary.get("share_positive")
    # Hit rate is for unsigned earnings reactions. Shrink it; do not treat it as a forecast.
    confidence = shrink(hit if hit is not None else np.nan, n)
    if exposure["hop"]:
        confidence *= 0.85 ** exposure["hop"]
    if event["novelty"] == "repeat":
        confidence *= 0.8
    tradable = not reasons
    score = abs(expected) - cost
    side = "watch"
    if exposure["direction"] > 0:
        side = "long research"
    elif exposure["direction"] < 0:
        side = "short research"
    return {
        "ticker": ticker,
        "event_ticker": event["ticker"],
        "event_type": event["event_type"],
        "hop": exposure["hop"],
        "relation": exposure["relation"],
        "why": exposure["why"],
        "direction": exposure["direction"],
        "side": side,
        "expected_abnormal": None if not np.isfinite(expected) else round(float(expected), 4),
        "realized_abnormal": None if not np.isfinite(moved) else round(float(moved), 4),
        "adv": None if not np.isfinite(liq["adv"]) else round(float(liq["adv"]), 0),
        "vol": None if not np.isfinite(liq["vol"]) else round(float(liq["vol"]), 3),
        "cost_bps": cost * 10000,
        "confidence": round(float(confidence), 3),
        "score": round(float(score), 4),
        "tradable": tradable,
        "blockers": reasons,
        "entry": "Next session open" if entry is None else f"Open of {entry.date()}",
        "horizon_days": HORIZON,
        "invalidate": "Exit if the abnormal move versus SPY exceeds the expected move against the hypothesis, or a later filing reverses the catalyst.",
        "exit": f"Exit at the close {HORIZON} trading days after entry, unless invalidated earlier.",
        "evidence": event.get("evidence") or [],
        "source": event.get("url"),
        "event_id": event["event_id"],
        "accepted_at": event["accepted_at"],
        "available_at": event["available_at"],
        "extractor": event.get("extractor"),
        "tone": event.get("tone"),
        "novelty": event.get("novelty"),
    }


def rank(rows):
    frame = pd.DataFrame(rows)
    if frame.empty:
        return frame
    live = frame[frame.tradable].sort_values(["score", "confidence"], ascending=False)
    blocked = frame[~frame.tradable].sort_values(["score"], ascending=False)
    return pd.concat([live, blocked], ignore_index=True)
