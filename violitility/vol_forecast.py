"""VIX vs. subsequent S&P 500 realized volatility, plus a walk-forward HAR forecast.
Setup: pip install yfinance pandas numpy matplotlib
Run:   python vol_forecast.py
"""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

H = 21  # trading days, roughly the VIX's 30 calendar days


def load():
    import yfinance as yf
    px = yf.download(["^GSPC", "^VIX"], start="1990-01-01", auto_adjust=False)["Close"]
    if px.empty or px.isna().all().any():
        raise SystemExit("Download failed. Update yfinance or try again later.")
    return px.dropna()


def build(px):
    r2 = np.log(px["^GSPC"]).diff() ** 2
    df = pd.DataFrame({"vix": px["^VIX"] / 100})
    # annualized variance over the past day, week and month
    for name, n in [("d", 1), ("w", 5), ("m", H)]:
        df[name] = r2.rolling(n).mean() * 252
    df["future"] = df["m"].shift(-H)  # variance over the NEXT H days
    return df.dropna(subset=["vix", "d", "w", "m"])

def har_forecast(df, cols=("d", "w", "m"), min_train=1000, refit=21):
    # the floor avoids log(0) on days with no price change
    X = np.log(df[list(cols)].clip(lower=1e-5)).to_numpy()
    X = np.column_stack([np.ones(len(X)), X])
    y = np.log(df["future"].to_numpy())
    pred = np.full(len(df), np.nan)
    for t in range(min_train + H, len(df), refit):
        end = t - H + 1  # only targets already fully observed at day t
        beta = np.linalg.lstsq(X[:end], y[:end], rcond=None)[0]
        s2 = np.var(y[:end] - X[:end] @ beta)  # log-to-level correction
        pred[t:t + refit] = np.exp(X[t:t + refit] @ beta + s2 / 2)
    return pd.Series(np.sqrt(pred), index=df.index)


def main(px):
    df = build(px)
    df["vix_var"] = df["vix"] ** 2
    df["har"] = har_forecast(df)
    df["vix_adj"] = har_forecast(df, cols=("vix_var",))
    df["har_vix"] = har_forecast(df, cols=("d", "w", "m", "vix_var"))
    df["trailing"] = np.sqrt(df["m"])
    df["realized"] = np.sqrt(df["future"])

    test = df.dropna(subset=["har", "realized"])
    print(f"Test period: {test.index[0].date()} to {test.index[-1].date()}")
    print("\nForecast error in volatility points (lower is better)")
    for col in ["vix", "trailing", "har", "vix_adj", "har_vix"]:
        e = (test[col] - test["realized"]) * 100
        print(f"{col:>9}: RMSE {np.sqrt((e**2).mean()):.2f}   bias {e.mean():+.2f}")
        cols = ["vix", "har", "vix_adj", "har_vix"]
    err2 = (test[cols].sub(test["realized"], axis=0) * 100) ** 2
    print("\nRMSE by year")
    print(np.sqrt(err2.groupby(test.index.year).mean()).round(2).to_string())
    gap = (test["vix"] - test["realized"]) * 100
    print(f"\nVIX above later realized vol: {(gap > 0).mean():.0%} of days")
    print(f"Median gap {gap.median():+.1f}, worst {gap.min():+.1f} points")

    last = df.iloc[-1]
    print(f"\n{df.index[-1].date()}: VIX {last.vix:.1%}, HAR forecast {last.har:.1%}")
    print(np.sqrt(last[["d", "w", "m"]].astype(float)))
    print(np.log(px["^GSPC"]).diff().tail(21) * 100)

    fig, ax = plt.subplots(2, 1, figsize=(12, 8), sharex=True)
    (df[["vix", "realized", "har"]] * 100).plot(ax=ax[0], lw=0.8)
    ax[0].set_ylabel("Annualized vol (%)")
    ((df["vix"] - df["realized"]) * 100).plot(ax=ax[1], lw=0.8)
    ax[1].axhline(0, color="black", lw=0.8)
    ax[1].set_ylabel("VIX minus next-month realized")
    plt.tight_layout()
    plt.savefig("vol_forecast.png", dpi=150)


if __name__ == "__main__":
    main(load())