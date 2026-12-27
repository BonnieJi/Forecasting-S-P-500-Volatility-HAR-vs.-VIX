"""Point-in-time event panel for the strategy comparison.

Decision time is the close of the first session that traded on the news.
Entry is the next open. The five-day outcome is unknown at the decision.
"""
import numpy as np
import pandas as pd

from eventkit import market, regress, timing

HORIZON = 5
MIN_ADV = 20_000_000
PARTICIPATION = 0.05
MAX_NOTIONAL = 100_000


def _wide(prices, field):
    return prices.pivot(index="date", columns="ticker", values=field).sort_index()


def _regime(spy_close):
    ma = spy_close.rolling(60).mean()
    vol = np.log(spy_close).diff().rolling(20).std() * np.sqrt(252)
    vol_cut = vol.shift(1).rolling(60).median()
    return pd.DataFrame({
        "spy_trend": (spy_close > ma).astype(float),
        "spy_vol": vol,
        "high_vol": (vol > vol_cut).astype(float),
    })


def build(events, prices, universe):
    base = regress.build_panel(events, prices, universe)
    if base.empty:
        return base
    opens = _wide(prices, "open")
    closes = _wide(prices, "close")
    regime = _regime(closes["SPY"])
    rows = []
    for rec in base.itertuples(index=False):
        reaction = pd.Timestamp(rec.reaction_day)
        entry = pd.Timestamp(rec.entry)
        if entry not in opens.index or rec.ticker not in opens.columns:
            continue
        loc = opens.index.get_loc(entry)
        exit_loc = loc + HORIZON
        if exit_loc >= len(opens.index):
            continue
        exit_day = opens.index[exit_loc]
        entry_open = float(opens.at[entry, rec.ticker])
        exit_close = float(closes.at[exit_day, rec.ticker])
        if entry_open <= 0 or exit_close <= 0:
            continue
        adv = float(np.exp(rec.log_adv)) if np.isfinite(rec.log_adv) else np.nan
        one_way = market.cost_bps(adv) / 10000
        state = regime.loc[reaction] if reaction in regime.index else None
        rows.append({
            **rec._asdict(),
            "event_type": "earnings",
            "taxonomy": "earnings_release",
            "decision": str(reaction.date()),
            "exit": str(exit_day.date()),
            "decision_at": timing.close_at(reaction).isoformat(),
            "entry_at": timing.open_at(entry).isoformat(),
            "exit_at": timing.close_at(exit_day).isoformat(),
            "entry_open": entry_open,
            "exit_close": exit_close,
            "y_raw_5": exit_close / entry_open - 1,
            "adv": adv,
            "one_way_cost": one_way,
            "round_trip_cost": 2 * one_way,
            "capacity": min(MAX_NOTIONAL, PARTICIPATION * adv) if np.isfinite(adv) else np.nan,
            "spy_trend": None if state is None else float(state.spy_trend),
            "spy_vol": None if state is None else float(state.spy_vol),
            "high_vol": None if state is None else float(state.high_vol),
        })
    panel = pd.DataFrame(rows)
    panel["reaction_day"] = pd.to_datetime(panel["reaction_day"])
    panel["entry"] = pd.to_datetime(panel["entry"])
    panel["exit_day"] = pd.to_datetime(panel["exit"])
    return panel
