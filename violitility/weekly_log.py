"""Frozen model (HAR + VIX + down days): yearly check and weekly log.
Keep vol_weekly.py in the same folder. Run: python weekly_log.py
"""
import os
import numpy as np
import pandas as pd
import vol_weekly as v

BASE = ["d", "w", "m", "vix"]
FULL = BASE + ["down_d", "down_w", "down_m"]
LOG = "forecast_log.csv"


def finished_days(px):
    """Drop today's row if New York has not closed yet."""
    now = pd.Timestamp.now(tz="America/New_York")
    if now.hour * 60 + now.minute < 16 * 60 + 15:
        px = px[px.index.date < now.date()]
    return px


def main(px):
    df = v.build(px)
    preds = pd.DataFrame({"har_vix": v.forecast(df, BASE), "down": v.forecast(df, FULL)})
    real = np.sqrt(df["future"])
    ok = preds.notna().all(axis=1) & real.notna()
    err2 = (preds[ok].sub(real[ok], axis=0) * 100) ** 2
    years = np.sqrt(err2.groupby(err2.index.year).mean())
    years["gain"] = years["har_vix"] - years["down"]  # positive = down days helped
    print(years.round(2).to_string())
    print(f"Down days helped in {(years.gain > 0).sum()} of {len(years)} years")

    # weekly log: one row per data date, never overwritten
    log = pd.read_csv(LOG) if os.path.exists(LOG) else pd.DataFrame(columns=[
        "data_date", "spx", "forecast_vol", "straddle_bid", "straddle_ask", "realized_vol"])
    day = str(df.index[-1].date())
    if day not in set(log["data_date"]):
        row = {"data_date": day, "spx": round(float(px["^GSPC"].iloc[-1]), 2),
               "forecast_vol": round(float(preds["down"].iloc[-1]) * 100, 2)}
        log = pd.concat([log, pd.DataFrame([row])], ignore_index=True)
    # fill in what actually happened for older rows
    done = (real.dropna() * 100).round(2)
    done.index = done.index.strftime("%Y-%m-%d")
    log["realized_vol"] = log["data_date"].map(done)
    log.to_csv(LOG, index=False)
    print("\n" + log.tail(5).to_string(index=False))


if __name__ == "__main__":
    main(finished_days(v.load()))