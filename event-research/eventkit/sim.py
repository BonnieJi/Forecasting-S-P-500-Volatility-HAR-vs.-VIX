"""Event-driven simulator. Fills use the next open and the scheduled exit close."""
import numpy as np
import pandas as pd

CAPITAL = 1_000_000


def _price(panel, ticker, day, field):
    hit = panel[(panel.ticker == ticker) & (panel.date == day)]
    if hit.empty:
        return np.nan
    return float(hit.iloc[0][field])


def simulate(decisions, prices):
    px = prices.copy()
    px["date"] = pd.to_datetime(px["date"])
    calendar = sorted(px.loc[px.ticker == "SPY", "date"].unique())
    orders = [d for d in decisions if d["side"] != 0]
    for d in orders:
        # Guard against look-ahead: usable first, then decided, then filled.
        if not pd.Timestamp(d["available_at"]) < pd.Timestamp(d["decision_at"]) < pd.Timestamp(d["entry_at"]):
            raise ValueError(f"{d['event_id']} would trade before its information was available")
    orders.sort(key=lambda d: (d["entry"], d["ticker"]))
    if not orders:
        return {"trades": [], "equity": [], "metrics": _empty_metrics()}
    start = min(d["entry"] for d in orders)
    end = max(d["exit"] for d in orders)
    days = [d for d in calendar if start <= d <= end]
    cash = CAPITAL
    open_pos = []
    trades = []
    equity_rows = []
    pending = list(orders)
    for day in days:
        still = []
        for order in pending:
            if order["entry"] != day:
                still.append(order)
                continue
            if any(p["ticker"] == order["ticker"] for p in open_pos):
                continue
            px_open = _price(px, order["ticker"], day, "open")
            notional = order["notional"]
            if not np.isfinite(px_open) or px_open <= 0 or notional <= 0:
                continue
            if order["side"] > 0 and cash < notional * (1 + order["cost"]):
                continue
            if order["side"] < 0 and cash < notional:
                continue
            shares = notional / px_open
            if order["side"] > 0:
                cash -= notional * (1 + order["cost"])
            else:
                cash += notional * (1 - order["cost"])
            open_pos.append({**order, "shares": shares, "entry_px": px_open})
        pending = still
        remaining = []
        for pos in open_pos:
            if pos["exit"] != day:
                remaining.append(pos)
                continue
            px_close = _price(px, pos["ticker"], day, "close")
            if not np.isfinite(px_close) or px_close <= 0:
                remaining.append(pos)
                continue
            if pos["side"] > 0:
                proceeds = pos["shares"] * px_close * (1 - pos["cost"])
                cash += proceeds
                net = proceeds / (pos["shares"] * pos["entry_px"] * (1 + pos["cost"])) - 1
            else:
                cover = pos["shares"] * px_close * (1 + pos["cost"])
                cash -= cover
                net = (pos["shares"] * pos["entry_px"] * (1 - pos["cost"]) - cover) / (pos["shares"] * pos["entry_px"])
            trades.append({
                "ticker": pos["ticker"],
                "side": pos["side"],
                "entry": str(pos["entry"].date()),
                "exit": str(pos["exit"].date()),
                **{k: pos[k] for k in ("event_id", "available_at", "decision_at", "entry_at", "exit_at")},
                "notional": pos["notional"],
                "net": float(net),
                "prob": pos["prob"],
                "regime": pos["regime"],
                "capacity": pos["capacity"],
            })
        open_pos = remaining
        marked = cash
        for pos in open_pos:
            px_close = _price(px, pos["ticker"], day, "close")
            if not np.isfinite(px_close):
                continue
            if pos["side"] > 0:
                marked += pos["shares"] * px_close
            else:
                marked -= pos["shares"] * px_close
        equity_rows.append({"date": str(pd.Timestamp(day).date()), "equity": float(marked)})
    equity = pd.DataFrame(equity_rows)
    return {"trades": trades, "equity": equity_rows, "metrics": metrics(equity, trades)}


def _empty_metrics():
    return {
        "net_return": 0.0,
        "sharpe": None,
        "max_drawdown": 0.0,
        "turnover": 0.0,
        "trades": 0,
        "hit_rate": None,
        "brier": None,
        "capacity": None,
    }


def metrics(equity, trades):
    if equity.empty:
        return _empty_metrics()
    values = equity["equity"].to_numpy(dtype=float)
    rets = pd.Series(values).pct_change().dropna()
    peak = np.maximum.accumulate(values)
    drawdown = values / peak - 1
    traded = sum(2 * t["notional"] for t in trades)
    avg_equity = float(values.mean()) if len(values) else CAPITAL
    probs = [t["prob"] for t in trades if t["prob"] is not None]
    outcomes = [1.0 if t["net"] > 0 else 0.0 for t in trades if t["prob"] is not None]
    brier = float(np.mean((np.array(probs) - np.array(outcomes)) ** 2)) if probs else None
    sharpe = None
    if len(rets) > 2 and float(rets.std()) > 0:
        sharpe = float(rets.mean() / rets.std() * np.sqrt(252))
    return {
        "net_return": float(values[-1] / CAPITAL - 1),
        "sharpe": sharpe,
        "max_drawdown": float(drawdown.min()),
        "turnover": float(traded / avg_equity) if avg_equity else 0.0,
        "trades": len(trades),
        "hit_rate": None if not trades else float(np.mean([t["net"] > 0 for t in trades])),
        "brier": brier,
        "capacity": None if not trades else float(np.median([t["capacity"] for t in trades])),
        "mean_trade_net": None if not trades else float(np.mean([t["net"] for t in trades])),
    }


def by_regime(trades):
    out = {}
    for regime in ["uptrend", "downtrend", "high_vol", "low_vol"]:
        if regime in ("uptrend", "downtrend"):
            subset = [t for t in trades if t["regime"].split("|")[0] == regime]
        else:
            subset = [t for t in trades if t["regime"].split("|")[1] == regime]
        out[regime] = {
            "trades": len(subset),
            "mean_net": None if not subset else float(np.mean([t["net"] for t in subset])),
        }
    return out
