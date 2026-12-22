"""One-week S&P 500 volatility forecast (walk-forward).
Run: python vol_weekly.py
Optional events.csv next to this file, columns: date,event
  e.g. event = fomc, cpi or jobs; dates as YYYY-MM-DD.
  Use SCHEDULED release dates only (no emergency Fed meetings).
"""
import os
import numpy as np
import pandas as pd

H = 5  # forecast horizon in trading days


def load():
    import yfinance as yf
    px = yf.download(["^GSPC", "^VIX"], start="1990-01-01", auto_adjust=False)["Close"]
    if px.empty or px.isna().all().any():
        raise SystemExit("Download failed.")
    return px.dropna()


def build(px):
    r = np.log(px["^GSPC"]).diff()
    df = pd.DataFrame({"vix": np.log((px["^VIX"] / 100) ** 2)})
    for name, n in [("d", 1), ("w", 5), ("m", 21)]:
        var = (r ** 2).rolling(n).mean() * 252
        df[name] = np.log(var.clip(lower=1e-5))
        # share of that variance that came from DOWN days, always between 0 and 1
        down = (r.clip(upper=0) ** 2).rolling(n).mean() * 252
        df["down_" + name] = (down / var).where(var > 0, 0.5).where(var.notna())
    df["future"] = ((r ** 2).rolling(H).mean() * 252).shift(-H)
    return df.dropna(subset=df.columns.drop("future"))


def add_events(df, path="events.csv"):
    ev = pd.read_csv(path, parse_dates=["date"])
    # only test dates the file actually covers, for every event type
    first = ev.groupby("event")["date"].min().max()
    last = ev.groupby("event")["date"].max().min()
    week = pd.Timedelta(days=7)
    df = df[(df.index >= first) & (df.index <= last - week)].copy()
    names = []
    for name, group in ev.groupby("event"):
        dates = np.sort(group["date"].to_numpy())
        # number of releases in the 7 calendar days after each date
        df["ev_" + name] = (np.searchsorted(dates, df.index + week, side="right")
                            - np.searchsorted(dates, df.index, side="right"))
        names.append("ev_" + name)
    return df, names


def forecast(df, cols, window=None, min_train=1260, refit=5):
    X = np.column_stack([np.ones(len(df)), df[cols].to_numpy(dtype=float)])
    y = np.log(df["future"].clip(lower=1e-5).to_numpy())
    pred = np.full(len(df), np.nan)
    for t in range(min_train + H, len(df), refit):
        end = t - H + 1  # targets already observed
        start = 0 if window is None else max(0, end - window)
        beta = np.linalg.lstsq(X[start:end], y[start:end], rcond=None)[0]
        s2 = np.var(y[start:end] - np.sum(X[start:end] * beta, axis=1))
        pred[t:t + refit] = np.exp(np.sum(X[t:t + refit] * beta, axis=1) + s2 / 2)
    return pd.Series(np.sqrt(pred), index=df.index)


def report(df, models, windows, min_train):
    preds = pd.DataFrame({
        f"{m} [{w}]": forecast(df, cols, window, min_train)
        for m, cols in models.items() for w, window in windows.items()})
    real = np.sqrt(df["future"])
    ok = preds.notna().all(axis=1) & real.notna()  # same dates for everyone
    if not ok.any():
        print("Not enough history to test.")
        return
    err2 = (preds[ok].sub(real[ok], axis=0) * 100) ** 2
    out = pd.DataFrame({"RMSE all": np.sqrt(err2.mean()),
                        "RMSE 2020+": np.sqrt(err2[err2.index >= "2020"].mean())})
    print(f"Test: {err2.index[0].date()} to {err2.index[-1].date()}")
    print(out.round(2).to_string())


def main(px):
    df = build(px)
    base = ["d", "w", "m", "vix"]
    models = {"vix only": ["vix"], "har+vix": base,
              "har+vix+down": base + ["down_d", "down_w", "down_m"]}

    print("\n== Down days and training history ==")
    report(df, models, {"all": None, "10y": 2520, "5y": 1260}, min_train=2520)

    if os.path.exists("events.csv"):
        ev_df, ev_cols = add_events(df)
        print("\n== With vs. without events ==")
        best = models["har+vix"]
        report(ev_df, {"no events": best, "events": best + ev_cols},
               {"all": None}, min_train=1260)
    else:
        print("\nNo events.csv found, so the event test was skipped.")


if __name__ == "__main__":
    main(load())