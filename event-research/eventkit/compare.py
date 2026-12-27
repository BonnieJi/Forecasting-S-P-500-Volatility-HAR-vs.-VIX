"""Walk-forward comparison of four strategies on one information set."""
import numpy as np
import pandas as pd

from eventkit import panel as panelmod
from eventkit import inference, sim, strategies


def _complete(frame):
    cols = strategies.FEATURES + ["y_raw_5", "round_trip_cost", "capacity", "adv"]
    return frame.dropna(subset=cols).copy()


def _regime_label(row):
    trend = "uptrend" if row.spy_trend >= 0.5 else "downtrend"
    vol = "high_vol" if row.high_vol >= 0.5 else "low_vol"
    return f"{trend}|{vol}"


def _clock(row):
    return {k: getattr(row, k) for k in ("event_id", "available_at", "decision_at", "entry_at", "exit_at")}


def _uncertainty(trades):
    return inference.summarize(
        [t["net"] for t in trades], [t["ticker"] for t in trades], [t["entry"] for t in trades])


def _rule_history_before(ready, decision_day, rule_calls):
    history = {"rule_net": [], "raw": []}
    by_key = {c["event_id"]: c for c in rule_calls}
    for row in ready.itertuples(index=False):
        if row.exit_day >= decision_day:
            continue
        history["raw"].append(float(row.y_raw_5))
        call = by_key.get(row.event_id)
        if not call or call["side"] == 0:
            continue
        gross = row.y_raw_5 if call["side"] > 0 else -row.y_raw_5
        history["rule_net"].append(gross - row.round_trip_cost)
    return history


def run(events, prices, universe):
    built = panelmod.build(events, prices, universe)
    ready = _complete(built).sort_values(["reaction_day", "ticker"]).reset_index(drop=True)
    chosen = {name: [] for name in strategies.DECIDERS}
    considered = []
    rule_calls = []
    for row in ready.itertuples(index=False):
        train = ready[ready.exit_day < row.reaction_day]
        if len(train) < strategies.WARMUP:
            continue
        considered.append(f"{row.ticker}|{row.decision}")
        history = _rule_history_before(ready, row.reaction_day, rule_calls)
        for name, decide in strategies.DECIDERS.items():
            call = decide(row, history) if name == "rule" else decide(row, train)
            record = {
                "ticker": row.ticker,
                "side": int(call["side"]),
                "forecast": call["forecast"],
                "prob": None if call["prob"] is None else float(call["prob"]),
                "entry": row.entry,
                "exit": row.exit_day,
                "notional": float(row.capacity),
                "cost": float(row.one_way_cost),
                "capacity": float(row.capacity),
                "regime": _regime_label(row),
                "decision": row.decision,
                **_clock(row),
            }
            chosen[name].append(record)
            if name == "rule":
                rule_calls.append(record)
    results = {}
    for name, calls in chosen.items():
        simulated = sim.simulate(calls, prices)
        trades = simulated["trades"]
        results[name] = {
            "metrics": simulated["metrics"],
            "uncertainty": _uncertainty(trades),
            "regimes": sim.by_regime(trades),
            "trades": trades,
            "equity": simulated["equity"],
            "decisions": len(calls),
            "signals": int(sum(c["side"] != 0 for c in calls)),
            "long_trades": int(sum(t["side"] > 0 for t in trades)),
            "short_trades": int(sum(t["side"] < 0 for t in trades)),
        }
    baseline_calls = []
    for row in ready.itertuples(index=False):
        train = ready[ready.exit_day < row.reaction_day]
        if len(train) < strategies.WARMUP:
            continue
        baseline_calls.append({
            "ticker": row.ticker,
            "side": 1,
            "forecast": None,
            "prob": 0.5,
            "entry": row.entry,
            "exit": row.exit_day,
            "notional": float(row.capacity),
            "cost": float(row.one_way_cost),
            "capacity": float(row.capacity),
            "regime": _regime_label(row),
            "decision": row.decision,
            **_clock(row),
        })
    baseline = sim.simulate(baseline_calls, prices)
    adjusted = inference.holm({
        name: block["uncertainty"]["p_clustered"]
        for name, block in results.items() if "p_clustered" in block["uncertainty"]
    })
    for name, p in adjusted.items():
        results[name]["uncertainty"]["p_after_trying_all_strategies"] = p
    tested = ready[ready.event_id.isin({c["event_id"] for c in baseline_calls})]
    capacity_5pct = float(ready.loc[ready.reaction_day >= pd.Timestamp(considered[0].split("|")[1]), "adv"].median() * 0.05) if considered else None
    same = len({tuple(c["decision"] + c["ticker"] for c in calls) for calls in chosen.values()}) == 1
    return {
        "paper_only": True,
        "decision_time": "Close of the first session with at least 30 minutes of trading after the filing was available",
        "entry": "Next open",
        "exit": "Close of the fifth session after entry",
        "cost": "One-way cost from the prior 20-day dollar volume, charged on entry and exit",
        "notional": "The lesser of $100,000 and 5% of 20-day dollar volume",
        "warmup_events": strategies.WARMUP,
        "information": strategies.FEATURES,
        "n_panel": int(len(built)),
        "n_decisions": len(considered),
        "same_events": same,
        "average_open_positions_if_all_traded": inference.concurrency(tested.entry, tested.exit_day) if len(tested) else None,
        "extractor_note": "Event economics are read by rules from each press release. No language model is used.",
        "strategies": results,
        "always_long": {
            "metrics": baseline["metrics"],
            "uncertainty": _uncertainty(baseline["trades"]),
            "trades": len(baseline["trades"]),
            "note": "Long every eligible event with the same fills, costs, notional cap, and cash limit.",
        },
        "median_capacity_5pct_adv": capacity_5pct,
        "caveat": "Current universe, Yahoo prices, no delisted names, no historical bid and ask. Not a live track record.",
    }
