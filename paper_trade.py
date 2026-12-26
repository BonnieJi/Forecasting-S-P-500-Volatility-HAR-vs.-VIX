"""Paper-trade the frozen weekly vol model against XSP weeklies.
Run after the close: python paper_trade.py

Model: HAR + VIX + down days, same walk-forward forecast as weekly_log.py.
Signal: forecast minus the ATM straddle's implied vol, both in annualized percent.
Sell an iron condor if the signal is at most -3, buy a straddle if it is at least +1.
Fills: buy at the ask, sell at the bid. One contract. Hold to expiry. Paper only.
December 24, 2026 is a test row and is not a real log entry.
"""
import os
from math import erf, log, sqrt

import numpy as np
import pandas as pd
import vol_weekly as v
import weekly_log as w

FULL = ["d", "w", "m", "vix", "down_d", "down_w", "down_m"]
LOG = "paper_log.csv"
FORECAST_LOG = "forecast_log.csv"

# Frozen rules. Thresholds are placeholders: implied usually sits above realized.
SELL_BELOW = -3.0
BUY_ABOVE = 1.0
CAPITAL0 = 5_000.0
CONTRACTS = 1
MAX_LOSS = 900.0  # one XSP contract; 0.5% of $5,000 would block every trade
FEE = 0.65  # dollars per XSP contract per leg, retail approximation
MULT = 100
WING = 3.0  # XSP points between short and long condor strikes
SD_SHORT = 1.0  # short condor strikes about this many implied stdevs from spot
TEST_DATES = {"2026-12-24"}

# NYSE full-day holidays, 2026-2028
HOLIDAYS = {
    "2026-01-01", "2026-01-19", "2026-02-16", "2026-04-03", "2026-05-25",
    "2026-06-19", "2026-07-03", "2026-09-07", "2026-11-26", "2026-12-25",
    "2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26", "2027-05-31",
    "2027-06-18", "2027-07-05", "2027-09-06", "2027-11-25", "2027-12-24",
    "2028-01-17", "2028-02-21", "2028-04-14", "2028-05-29", "2028-06-19",
    "2028-07-04", "2028-09-04", "2028-11-23", "2028-12-25",
}

COLS = [
    "data_date", "book", "xsp", "forecast_vol", "expiry", "straddle_strike",
    "straddle_bid", "straddle_ask", "implied_vol", "signal", "action",
    "contracts", "legs", "entry_cash", "fees", "max_risk", "capital",
    "status", "settle_xsp", "pnl",
]


def norm_cdf(x):
    return 0.5 * (1.0 + erf(x / sqrt(2.0)))


def bs_price(spot, strike, t, vol, call=True):
    if t <= 0 or vol <= 0:
        return max(spot - strike, 0.0) if call else max(strike - spot, 0.0)
    s = vol * sqrt(t)
    d1 = (log(spot / strike) + 0.5 * vol * vol * t) / s
    d2 = d1 - s
    if call:
        return spot * norm_cdf(d1) - strike * norm_cdf(d2)
    return strike * norm_cdf(-d2) - spot * norm_cdf(-d1)


def straddle_iv(price, spot, strike, t):
    """Black-Scholes vol that matches the straddle mid, r = q = 0."""
    if not (price > 0 and spot > 0 and strike > 0 and t > 0):
        return np.nan
    lo, hi = 1e-4, 3.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        model = bs_price(spot, strike, t, mid, True) + bs_price(spot, strike, t, mid, False)
        if model > price:
            hi = mid
        else:
            lo = mid
    return 0.5 * (lo + hi)


def is_session(day):
    d = pd.Timestamp(day)
    return d.weekday() < 5 and d.strftime("%Y-%m-%d") not in HOLIDAYS


def sessions_after(day, n=None, until=None):
    d = pd.Timestamp(day)
    out = []
    while True:
        d += pd.Timedelta(days=1)
        if is_session(d):
            out.append(d)
            if n is not None and len(out) >= n:
                return out
            if until is not None and d >= pd.Timestamp(until):
                return out
        if until is not None and d > pd.Timestamp(until) + pd.Timedelta(days=10):
            return out
        if n is None and until is None:
            raise ValueError("need n or until")


def pick_expiry(day, listed):
    """Expiry on or just after the 5th trading day ahead, matching the forecast."""
    target = sessions_after(day, n=v.H)[-1]
    dates = sorted(pd.Timestamp(x) for x in listed)
    later = [d for d in dates if d >= target]
    if later:
        return later[0]
    return dates[-1] if dates else None


def quote_ok(bid, ask):
    return pd.notna(bid) and pd.notna(ask) and bid > 0 and ask >= bid


def side_table(chain, call=True):
    df = (chain.calls if call else chain.puts).copy()
    df["strike"] = df["strike"].astype(float)
    return df.set_index("strike").sort_index()


def get_quote(table, strike):
    if strike not in table.index:
        return None
    row = table.loc[strike]
    if isinstance(row, pd.DataFrame):
        row = row.iloc[0]
    bid, ask = float(row["bid"]), float(row["ask"])
    if not quote_ok(bid, ask):
        return None
    return bid, ask


def nearest_strike(strikes, target):
    strikes = list(strikes)
    if not strikes:
        return None
    return min(strikes, key=lambda k: (abs(k - target), k))


def atm_strike(calls, puts, spot):
    """Listed strike nearest the live index. Quotes are checked by the caller."""
    common = set(calls.index) & set(puts.index)
    return nearest_strike(common, spot)


def build_condor(calls, puts, spot, iv, t):
    """Shorts near 1 stdev from the live index. Wings exactly WING points out.
    Returns None if a required strike or quote is missing.
    """
    move = spot * iv * sqrt(t) * SD_SHORT
    short_put = nearest_strike(puts.index, spot - move)
    short_call = nearest_strike(calls.index, spot + move)
    if short_put is None or short_call is None:
        return None
    long_put = short_put - WING
    long_call = short_call + WING
    quotes = {
        "short_put": get_quote(puts, short_put),
        "long_put": get_quote(puts, long_put),
        "short_call": get_quote(calls, short_call),
        "long_call": get_quote(calls, long_call),
    }
    if any(q is None for q in quotes.values()):
        return None
    if not (long_put < short_put < spot < short_call < long_call):
        return None
    spq, lpq = quotes["short_put"], quotes["long_put"]
    scq, lcq = quotes["short_call"], quotes["long_call"]
    credit = spq[0] + scq[0] - lpq[1] - lcq[1]  # sell shorts at bid, buy wings at ask
    return {
        "short_put": (short_put, spq), "long_put": (long_put, lpq),
        "short_call": (short_call, scq), "long_call": (long_call, lcq),
        "credit": credit, "width": WING,
    }


def intrinsic(spot, strike, call=True):
    return max(spot - strike, 0.0) if call else max(strike - spot, 0.0)


def load_log():
    if os.path.exists(LOG):
        return pd.read_csv(LOG)
    return pd.DataFrame(columns=COLS)


def real_rows(log):
    if log.empty or "book" not in log.columns:
        return log.iloc[0:0]
    return log[log["book"] == "real"]


def capital_now(log):
    closed = real_rows(log)
    closed = closed[closed["status"] == "closed"] if len(closed) else closed
    pnl = pd.to_numeric(closed["pnl"], errors="coerce").fillna(0).sum() if len(closed) else 0.0
    return CAPITAL0 + float(pnl)


def settle_open(log, px):
    """Close any open real trade whose expiry session is already in the price history.
    XSP settles at one tenth of the S&P 500 close.
    """
    if log.empty:
        return log
    closes = px["^GSPC"].copy() / 10.0
    idx = pd.DatetimeIndex(pd.to_datetime(closes.index))
    if idx.tz is not None:
        idx = idx.tz_convert("America/New_York").tz_localize(None)
    closes.index = idx.normalize()
    for i, row in log.iterrows():
        if row.get("book") != "real" or row.get("status") != "open":
            continue
        expiry = pd.Timestamp(row["expiry"]).normalize()
        if expiry not in closes.index:
            continue
        spot = float(closes.loc[expiry])
        n = int(row["contracts"])
        legs = parse_legs(row["legs"])
        value = 0.0
        itm = 0
        for name, (strike, _) in legs.items():
            call = "call" in name
            long_leg = row["action"] == "long_straddle" or name.startswith("long")
            qty = 1 if long_leg else -1
            ivol = intrinsic(spot, strike, call)
            value += qty * ivol
            if ivol > 0:
                itm += 1
        settle_fees = FEE * n * itm
        pnl = float(row["entry_cash"]) + value * MULT * n - float(row["fees"]) - settle_fees
        log.at[i, "settle_xsp"] = round(spot, 2)
        log.at[i, "fees"] = round(float(row["fees"]) + settle_fees, 2)
        log.at[i, "pnl"] = round(pnl, 2)
        log.at[i, "status"] = "closed"
        log.at[i, "capital"] = round(capital_now(log), 2)
    return log


def parse_legs(text):
    legs = {}
    for part in str(text).split(";"):
        if not part or part == "nan":
            continue
        name, rest = part.split(":")
        strike = float(rest.split("@")[0])
        legs[name] = (strike, None)
    return legs


def format_legs(pairs):
    bits = []
    for name, strike, fill in pairs:
        bits.append(f"{name}:{strike:g}@{fill:.2f}")
    return ";".join(bits)


def fill_forecast_log(day, bid, ask):
    if not os.path.exists(FORECAST_LOG):
        return
    fl = pd.read_csv(FORECAST_LOG)
    hit = fl["data_date"] == day
    if hit.any():
        fl.loc[hit, "straddle_bid"] = round(bid, 2)
        fl.loc[hit, "straddle_ask"] = round(ask, 2)
        fl.to_csv(FORECAST_LOG, index=False)


def decide(forecast_pct, implied_pct):
    signal = forecast_pct - implied_pct
    if signal <= SELL_BELOW:
        return signal, "iron_condor"
    if signal >= BUY_ABOVE:
        return signal, "long_straddle"
    return signal, "none"


def live_xsp(tk):
    px = tk.fast_info.last_price
    if px is None or not np.isfinite(px) or px <= 0:
        raise SystemExit("No live XSP index level.")
    return float(px)


def main(px):
    import yfinance as yf

    df = v.build(px)
    forecast = v.forecast(df, FULL)
    day = str(df.index[-1].date())
    fvol = float(forecast.iloc[-1]) * 100
    book = "test" if day in TEST_DATES else "real"

    log = load_log()
    log = settle_open(log, px)
    capital = capital_now(log)

    already = (not log.empty) and day in set(log["data_date"].astype(str))
    open_trade = (not real_rows(log).empty) and (real_rows(log)["status"] == "open").any()

    tk = yf.Ticker("^XSP")
    spot = live_xsp(tk)
    listed = list(tk.options)
    expiry = pick_expiry(day, listed)
    if expiry is None:
        raise SystemExit("No XSP option expiries.")
    expiry_s = str(expiry.date())
    chain = tk.option_chain(expiry_s)
    calls, puts = side_table(chain, True), side_table(chain, False)
    strike = atm_strike(calls, puts, spot)
    if strike is None:
        raise SystemExit(f"No ATM strike for {expiry_s}.")
    cq, pq = get_quote(calls, strike), get_quote(puts, strike)

    n_cal = (expiry - pd.Timestamp(day)).days
    n_td = len(sessions_after(day, until=expiry))
    t = n_cal / 365.0

    print(f"{day}  XSP {spot:.2f}  expiry {expiry_s}  ({n_td} sessions, {n_cal} calendar days)  [{book}]")

    if cq is None or pq is None:
        print(f"ATM {strike:g} has no straddle quote. Skip.")
        implied_pct, signal, action = np.nan, np.nan, "skip"
        straddle_bid = straddle_ask = np.nan
        ca = pa = np.nan
    else:
        cb, ca = cq
        pb, pa = pq
        straddle_bid, straddle_ask = cb + pb, ca + pa
        straddle_mid = 0.5 * (straddle_bid + straddle_ask)
        iv_cal = straddle_iv(straddle_mid, spot, strike, t)
        # Put the straddle on the same 252-day annualized scale as the forecast.
        iv = iv_cal * sqrt((n_cal / 365.0) * (252.0 / n_td))
        implied_pct = iv * 100
        signal, action = decide(fvol, implied_pct)
        print(f"Forecast {fvol:.2f}   straddle IV {implied_pct:.2f}   signal {signal:+.2f}")
        print(f"ATM {strike:g}  straddle bid/ask {straddle_bid:.2f}/{straddle_ask:.2f}  capital {capital:,.0f}")
        fill_forecast_log(day, straddle_bid, straddle_ask)

    if already:
        print("Already logged this data date.")
        log.to_csv(LOG, index=False)
        print(log.tail(5).to_string(index=False))
        return

    row = {
        "data_date": day, "book": book, "xsp": round(spot, 2),
        "forecast_vol": round(fvol, 2), "expiry": expiry_s,
        "straddle_strike": strike,
        "straddle_bid": None if pd.isna(straddle_bid) else round(float(straddle_bid), 2),
        "straddle_ask": None if pd.isna(straddle_ask) else round(float(straddle_ask), 2),
        "implied_vol": None if pd.isna(implied_pct) else round(float(implied_pct), 2),
        "signal": None if pd.isna(signal) else round(float(signal), 2),
        "action": action, "contracts": 0, "legs": "", "entry_cash": 0.0,
        "fees": 0.0, "max_risk": 0.0, "capital": round(capital, 2),
        "status": "test" if book == "test" else "flat",
        "settle_xsp": np.nan, "pnl": np.nan,
    }

    if open_trade:
        row["action"] = "hold"
        print("Open trade still held to expiry; no new entry.")
    elif action in ("none", "skip") and (cq is None or pq is None):
        pass
    elif action == "none":
        print("No trade: signal inside the band.")
    elif action == "skip":
        print("Skip: ATM straddle quote missing.")
    else:
        if action == "long_straddle":
            debit = ca + pa
            fee_entry = 2 * FEE
            risk_one = debit * MULT + fee_entry + FEE
            if risk_one > MAX_LOSS:
                row["action"] = "skip"
                print(f"Skip long straddle: one contract risks {risk_one:.0f}, cap {MAX_LOSS:.0f}.")
            else:
                row.update({
                    "contracts": CONTRACTS,
                    "legs": format_legs([("long_call", strike, ca), ("long_put", strike, pa)]),
                    "entry_cash": round(-debit * MULT * CONTRACTS, 2),
                    "fees": round(fee_entry * CONTRACTS, 2),
                    "max_risk": round(risk_one * CONTRACTS, 2),
                    "status": "test" if book == "test" else "open",
                })
                print(f"Paper buy {CONTRACTS} straddle {strike:g} at ask {debit:.2f}, risk {risk_one:.0f}.")
        else:
            iv_cal = straddle_iv(0.5 * (straddle_bid + straddle_ask), spot, strike, t)
            condor = build_condor(calls, puts, spot, iv_cal, t)
            if condor is None:
                row["action"] = "skip"
                print("Skip iron condor: a short or 3-point wing has no quote.")
            elif condor["credit"] <= 0:
                row["action"] = "skip"
                print("Skip iron condor: credit not positive after bid/ask.")
            else:
                fee_entry = 4 * FEE
                risk_one = (condor["width"] - condor["credit"]) * MULT + fee_entry + 2 * FEE
                if risk_one > MAX_LOSS:
                    row["action"] = "skip"
                    print(f"Skip iron condor: one contract risks {risk_one:.0f}, cap {MAX_LOSS:.0f}.")
                else:
                    legs = format_legs([
                        ("long_put", condor["long_put"][0], condor["long_put"][1][1]),
                        ("short_put", condor["short_put"][0], condor["short_put"][1][0]),
                        ("short_call", condor["short_call"][0], condor["short_call"][1][0]),
                        ("long_call", condor["long_call"][0], condor["long_call"][1][1]),
                    ])
                    row.update({
                        "contracts": CONTRACTS, "legs": legs,
                        "entry_cash": round(condor["credit"] * MULT * CONTRACTS, 2),
                        "fees": round(fee_entry * CONTRACTS, 2),
                        "max_risk": round(risk_one * CONTRACTS, 2),
                        "status": "test" if book == "test" else "open",
                    })
                    print(f"Paper sell {CONTRACTS} iron condor, credit {condor['credit']:.2f}, "
                          f"width {condor['width']:.0f}, risk {risk_one:.0f}.")
                    print(legs)

    if book == "test":
        row["status"] = "test"
        print("Marked as a test. This row is not a real log entry.")

    if log.empty:
        log = pd.DataFrame([row], columns=COLS)
    else:
        log = pd.concat([log, pd.DataFrame([row])], ignore_index=True)
    log.to_csv(LOG, index=False)
    print("\n" + log.tail(5).to_string(index=False))


if __name__ == "__main__":
    main(w.finished_days(v.load()))
