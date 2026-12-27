"""Prices, liquidity, and event reactions. Yahoo data, not a point-in-time tape."""
from pathlib import Path

import numpy as np
import pandas as pd

CACHE = Path(__file__).resolve().parents[1] / "cache"


def load_prices(tickers, start="2023-01-01"):
    import yfinance as yf
    path = CACHE / "prices.csv"
    need = sorted(set(tickers) | {"SPY"})
    if path.exists():
        cached = pd.read_csv(path, parse_dates=["date"])
        have = set(cached.ticker)
        fresh = cached.date.max() >= pd.Timestamp.today().normalize() - pd.Timedelta(days=3)
        if fresh and set(need) <= have:
            return cached
    raw = yf.download(need, start=start, auto_adjust=True, progress=False, group_by="ticker", threads=True)
    rows = []
    for ticker in need:
        if isinstance(raw.columns, pd.MultiIndex):
            if ticker not in raw.columns.get_level_values(0):
                continue
            frame = raw[ticker].dropna(how="all")
        else:
            frame = raw.dropna(how="all")
        if frame.empty:
            continue
        part = frame.reset_index()
        part["ticker"] = ticker
        part = part.rename(columns={"Date": "date", "Open": "open", "Close": "close", "Volume": "volume"})
        rows.append(part[["date", "ticker", "open", "close", "volume"]])
    prices = pd.concat(rows, ignore_index=True)
    prices["date"] = pd.to_datetime(prices["date"]).dt.tz_localize(None)
    CACHE.mkdir(exist_ok=True)
    prices.to_csv(path, index=False)
    return prices


def panel(prices, ticker):
    df = prices[prices.ticker == ticker].sort_values("date").drop_duplicates("date")
    return df.set_index("date")


def next_session(index, when):
    """First session strictly after the New York acceptance time's session rule.
    Decisions are assumed to be made after the filing is public, so entry is the next open.
    """
    stamp = pd.Timestamp(when)
    if stamp.tzinfo is None:
        stamp = stamp.tz_localize("UTC")
    day = stamp.tz_convert("America/New_York").tz_localize(None).normalize()
    later = index[index > day]
    if len(later) == 0:
        return None
    return later[0]


def window_return(df, start, sessions):
    if start is None or start not in df.index:
        return np.nan
    loc = df.index.get_loc(start)
    end = loc + sessions
    if end >= len(df):
        return np.nan
    entry = float(df.iloc[loc]["open"])
    exit_px = float(df.iloc[end]["close"])
    if entry <= 0:
        return np.nan
    return exit_px / entry - 1


def abnormal(prices, ticker, start, sessions):
    stock = window_return(panel(prices, ticker), start, sessions)
    bench = window_return(panel(prices, "SPY"), start, sessions)
    if not np.isfinite(stock) or not np.isfinite(bench):
        return np.nan
    return stock - bench


def liquidity(prices, ticker, asof):
    df = panel(prices, ticker)
    df = df[df.index <= pd.Timestamp(asof)]
    tail = df.tail(20)
    if len(tail) < 10:
        return {"adv": np.nan, "vol": np.nan, "last": np.nan}
    dollar = (tail["close"] * tail["volume"]).mean()
    rets = np.log(tail["close"]).diff().dropna()
    return {
        "adv": float(dollar),
        "vol": float(rets.std() * np.sqrt(252)) if len(rets) else np.nan,
        "last": float(tail["close"].iloc[-1]),
    }


def cost_bps(adv):
    if not np.isfinite(adv) or adv < 5_000_000:
        return 40.0
    if adv < 20_000_000:
        return 20.0
    if adv < 100_000_000:
        return 10.0
    return 5.0


def realized_since(prices, ticker, entry_day):
    df = panel(prices, ticker)
    spy = panel(prices, "SPY")
    if entry_day is None or entry_day not in df.index or entry_day not in spy.index:
        return np.nan
    stock = float(df.loc[entry_day:, "close"].iloc[-1]) / float(df.loc[entry_day, "open"]) - 1
    bench = float(spy.loc[entry_day:, "close"].iloc[-1]) / float(spy.loc[entry_day, "open"]) - 1
    return stock - bench
