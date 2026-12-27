"""Replay the frozen paper_trade.py rules on historical Friday quotes.
Put Cboe DataShop "Option Quote Intervals" files (.zip or .csv) in quotes/, then
run: python backtest.py

Each Friday: forecast from the previous close, quotes and index level at 10:30 ET,
one contract, held to expiry, settled at one tenth of the S&P 500 close.
^SPX files also work: strikes and prices are divided by 10 to stand in for XSP.
"""
import glob
import sys

import numpy as np
import pandas as pd
import paper_trade as p
import vol_weekly as v
import weekly_log as w

QUOTE_TIME = "10:30"  # New York time; in Cboe's 60-minute files and Yahoo's hourly bars
OUT = "backtest_log.csv"
SCALE = {"^XSP": 1.0, "^SPX": 10.0}
USE = ["underlying_symbol", "quote_datetime", "root", "expiration", "strike",
       "option_type", "bid", "ask"]


def load_quotes(paths, clock=QUOTE_TIME):
    """Friday quotes at the fixed time, in XSP units. PM-settled contracts only."""
    parts = []
    for path in paths:
        q = pd.read_csv(path, usecols=USE)
        q = q[q["underlying_symbol"].isin(SCALE.keys()) & (q["root"] != "SPX")]
        when = pd.to_datetime(q["quote_datetime"])
        keep = (when.dt.strftime("%H:%M") == clock) & (when.dt.weekday == 4)
        q = q[keep].copy()
        q["date"] = when[keep].dt.normalize()
        parts.append(q)
    q = pd.concat(parts, ignore_index=True)
    if q["underlying_symbol"].nunique() > 1:
        raise SystemExit("Use XSP files or SPX files, not both.")
    q["expiration"] = pd.to_datetime(q["expiration"])
    scale = q["underlying_symbol"].map(SCALE)
    for col in ["strike", "bid", "ask"]:
        q[col] = q[col] / scale
    return q


def index_levels(clock=QUOTE_TIME):
    """XSP level at the fixed time. Yahoo keeps about 730 trading days of hourly bars."""
    import yfinance as yf
    h = yf.Ticker("^XSP").history(interval="60m", period="730d")["Open"]
    h.index = h.index.tz_convert("America/New_York")
    h = h[h.index.strftime("%H:%M") == clock]
    h.index = h.index.tz_localize(None).normalize()
    return h


def decide_trade(day, spot, fvol, quotes):
    """Same steps as paper_trade.main. `day` is the forecast date (the previous close)."""
    row = {"action": "skip", "reason": "", "legs": "", "entry_cash": 0.0,
           "fees": 0.0, "max_risk": 0.0}
    expiry = p.pick_expiry(day, quotes["expiration"].unique())
    chain = quotes[quotes["expiration"] == expiry]
    side = {t: g.set_index("strike")[["bid", "ask"]].sort_index()
            for t, g in chain.groupby("option_type")}
    calls, puts = side["C"], side["P"]
    strike = p.atm_strike(calls, puts, spot)
    row.update(expiry=expiry, strike=strike)
    cq, pq = p.get_quote(calls, strike), p.get_quote(puts, strike)
    if cq is None or pq is None:
        return dict(row, reason="no straddle quote")
    bid, ask = cq[0] + pq[0], cq[1] + pq[1]

    n_cal = (expiry - day).days
    n_td = len(p.sessions_after(day, until=expiry))
    t = n_cal / 365.0
    iv_cal = p.straddle_iv((bid + ask) / 2, spot, strike, t)
    implied = iv_cal * np.sqrt(t * 252.0 / n_td) * 100
    signal, action = p.decide(fvol, implied)
    row.update(straddle_bid=bid, straddle_ask=ask, implied_vol=implied, signal=signal)
    if action == "none":
        return dict(row, action="none", reason="inside band")

    if action == "long_straddle":
        legs = [("long_call", strike, cq[1]), ("long_put", strike, pq[1])]
        cash = -ask * p.MULT
        fees = 2 * p.FEE
        risk = -cash + fees + p.FEE  # plus one in-the-money leg at expiry
    else:
        c = p.build_condor(calls, puts, spot, iv_cal, t)
        if c is None:
            return dict(row, reason="sell signal, missing condor quote")
        if c["credit"] <= 0:
            return dict(row, reason="sell signal, no credit")
        legs = [(n, c[n][0], c[n][1][1 if n.startswith("long") else 0])
                for n in ["long_put", "short_put", "short_call", "long_call"]]
        cash = c["credit"] * p.MULT
        fees = 4 * p.FEE
        risk = c["width"] * p.MULT - cash + fees + 2 * p.FEE
    row["max_risk"] = risk
    if risk > p.MAX_LOSS:
        side_name = "buy" if action == "long_straddle" else "sell"
        return dict(row, reason=f"{side_name} signal, over ${p.MAX_LOSS:.0f} cap")
    return dict(row, action=action, legs=p.format_legs(legs), entry_cash=cash, fees=fees)


def settle(row, close):
    """Profit in dollars. A straddle is (|close - strike| - price paid) * 100 - fees."""
    value, itm = 0.0, 0
    for name, (strike, _) in p.parse_legs(row["legs"]).items():
        pay = p.intrinsic(close, strike, "call" in name)
        value += pay if name.startswith("long") else -pay
        itm += pay > 0
    return row["entry_cash"] + value * p.MULT - row["fees"] - itm * p.FEE


def run(quotes, levels, forecast, closes):
    rows, busy_until = [], None
    for friday, q in quotes.groupby("date"):
        day = closes.index[closes.index < friday][-1]
        if friday not in levels.index:
            raise SystemExit(f"No {QUOTE_TIME} index level for {friday.date()}.")
        spot, fvol = float(levels[friday]), float(forecast[day]) * 100
        row = {"friday": friday, "forecast_date": day, "xsp": spot, "forecast_vol": fvol}
        if busy_until is not None and friday <= busy_until:
            rows.append(dict(row, action="hold", reason="earlier trade still open"))
            continue
        row.update(decide_trade(day, spot, fvol, q))
        if row["legs"]:
            busy_until = row["expiry"]
            if row["expiry"] in closes.index:
                row["settle_xsp"] = float(closes[row["expiry"]]) / 10
                row["pnl"] = settle(row, row["settle_xsp"])
        rows.append(row)
    cols = ["friday", "forecast_date", "xsp", "forecast_vol", "expiry", "strike",
            "straddle_bid", "straddle_ask", "implied_vol", "signal", "action", "reason",
            "legs", "entry_cash", "fees", "max_risk", "settle_xsp", "pnl"]
    return pd.DataFrame(rows).reindex(columns=cols)


def main():
    paths = sorted(glob.glob("quotes/*.zip") + glob.glob("quotes/*.csv"))
    if not paths:
        sys.exit("No quote files in quotes/. See the note at the top of this file.")
    quotes = load_quotes(paths)
    if quotes.empty:
        sys.exit(f"No Friday {QUOTE_TIME} XSP or SPX quotes in those files.")
    px = w.finished_days(v.load())
    out = run(quotes, index_levels(), v.forecast(v.build(px), p.FULL), px["^GSPC"])
    out.round(2).to_csv(OUT, index=False)
    print(out.drop(columns=["legs"]).round(2).to_string(index=False))
    print("\n" + out["action"].value_counts().to_string())
    done = out["pnl"].dropna()
    print(f"\n{len(done)} settled trades, total ${done.sum():,.2f} on ${p.CAPITAL0:,.0f}")


if __name__ == "__main__":
    main()
