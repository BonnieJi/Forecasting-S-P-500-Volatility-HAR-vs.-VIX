"""Uncertainty when observations are not independent.

Earnings events share companies, weeks and industries, and their holding periods
overlap. Treating each one as a fresh draw makes the error bars too narrow.
"""
import numpy as np
import pandas as pd
from scipy import stats

BOOTSTRAPS = 5000
BLOCK_WEEKS = 2


def _cluster_var(resid, groups):
    sums = pd.Series(resid).groupby(np.asarray(groups)).sum()
    g = len(sums)
    if g < 2:
        return np.nan, g
    return float((sums ** 2).sum()) / len(resid) ** 2 * g / (g - 1), g


def mean_test(values, company, week):
    """Mean with standard errors clustered by company and by calendar week together."""
    x = np.asarray(values, dtype=float)
    n = len(x)
    if n < 10:
        return {"n": n, "error": "too few observations"}
    resid = x - x.mean()
    naive = float(x.std(ddof=1) / np.sqrt(n))
    by_company, gc = _cluster_var(resid, company)
    by_week, gw = _cluster_var(resid, week)
    both, _ = _cluster_var(resid, [f"{a}|{b}" for a, b in zip(company, week)])
    joint = by_company + by_week - both
    # The two-way formula can go below its parts in small samples. Keep the largest.
    se = float(np.sqrt(np.nanmax([joint, by_company, by_week, naive ** 2])))
    t = float(x.mean() / se) if se > 0 else np.nan
    dof = min(gc, gw) - 1
    half = float(stats.t.ppf(0.975, dof)) * se
    return {
        "n": n,
        "companies": gc,
        "weeks": gw,
        "mean": float(x.mean()),
        "se_naive": naive,
        "se_clustered": se,
        "t_clustered": t,
        "p_clustered": float(2 * stats.t.sf(abs(t), dof)),
        "ci95_clustered": [float(x.mean() - half), float(x.mean() + half)],
        "effective_n": round(n * (naive / se) ** 2, 1),
    }


def block_bootstrap(values, dates, draws=BOOTSTRAPS, weeks=BLOCK_WEEKS, seed=0):
    """95% interval for the mean, resampling whole two-week blocks of calendar time."""
    x = np.asarray(values, dtype=float)
    day = pd.to_datetime(pd.Series(list(dates)))
    block = ((day - day.min()).dt.days // (7 * weeks)).to_numpy()
    sums = pd.Series(x).groupby(block).agg(["sum", "count"]).to_numpy(dtype=float)
    if len(sums) < 5:
        return {"blocks": len(sums), "error": "too few blocks"}
    pick = np.random.default_rng(seed).integers(0, len(sums), size=(draws, len(sums)))
    means = sums[pick, 0].sum(axis=1) / sums[pick, 1].sum(axis=1)
    return {
        "blocks": len(sums),
        "ci95": [float(v) for v in np.percentile(means, [2.5, 97.5])],
        "share_below_zero": float((means <= 0).mean()),
    }


def week_of(dates):
    return pd.to_datetime(pd.Series(list(dates))).dt.strftime("%G-W%V").tolist()


def summarize(values, company, dates):
    """Clustered test and block bootstrap for one list of outcomes."""
    keep = np.isfinite(np.asarray(values, dtype=float))
    values = np.asarray(values, dtype=float)[keep]
    company = np.asarray(list(company))[keep]
    dates = pd.to_datetime(pd.Series(list(dates)))[keep].tolist()
    if len(values) < 10:
        return {"n": int(len(values)), "error": "too few observations"}
    return {**mean_test(values, company, week_of(dates)), "bootstrap": block_bootstrap(values, dates)}


def holm(pvalues):
    """Adjust p-values for having tried several strategies."""
    names = sorted(pvalues, key=pvalues.get)
    out, floor = {}, 0.0
    for i, name in enumerate(names):
        floor = max(floor, min(1.0, pvalues[name] * (len(names) - i)))
        out[name] = floor
    return out


def concurrency(entry, exit_day):
    """Average number of holding periods open when each one is open, itself included."""
    a, b = pd.to_datetime(pd.Series(list(entry))), pd.to_datetime(pd.Series(list(exit_day)))
    return float(np.mean([((a <= y) & (b >= x)).sum() for x, y in zip(a, b)]))


# ---------- validation ----------

def folds(frame, first_test, hold_out_companies=False, groups=5):
    """Yield (train, test) by calendar quarter, always training on the past.

    A training event must have finished its holding period before the test quarter
    begins. With `hold_out_companies`, the tested companies are also absent from training.
    """
    quarter = frame["reaction_day"].dt.to_period("Q")
    names = sorted(frame["ticker"].unique())
    team = {name: i % groups for i, name in enumerate(names)}
    for q in sorted(quarter[quarter >= pd.Period(first_test, "Q")].unique()):
        past = frame[frame["exit_day"] < q.start_time]
        now = frame[quarter == q]
        if not hold_out_companies:
            yield past, now
            continue
        for g in range(groups):
            yield past[past["ticker"].map(team) != g], now[now["ticker"].map(team) == g]


def _ridge(train, test, features, target, penalty):
    # Missing fields become the training mean, which carries no information.
    mean, std = train[features].mean(), train[features].std().replace(0, 1).fillna(1)
    a = ((train[features] - mean) / std).fillna(0).clip(-5, 5).to_numpy()
    b = ((test[features] - mean) / std).fillna(0).clip(-5, 5).to_numpy()
    y = train[target].to_numpy()
    beta = np.linalg.solve(a.T @ a + penalty * np.eye(a.shape[1]), a.T @ (y - y.mean()))
    return y.mean() + b @ beta, np.full(len(test), y.mean())


def validate(frame, features, target, first_test, hold_out_companies=False, penalty=20.0, min_train=60):
    """Out-of-sample skill against always predicting the training mean."""
    parts = []
    for train, test in folds(frame, first_test, hold_out_companies):
        if len(train) < min_train or test.empty:
            continue
        pred, base = _ridge(train, test, features, target, penalty)
        parts.append(test.assign(pred=pred, base=base))
    if not parts:
        return {"n": 0}
    out = pd.concat(parts)
    y = out[target]
    gain = (y - out["base"]) ** 2 - (y - out["pred"]) ** 2
    return {
        "n": int(len(out)),
        "correlation": float(np.corrcoef(out["pred"], y)[0, 1]),
        "r2_vs_mean": float(1 - ((y - out["pred"]) ** 2).sum() / ((y - out["base"]) ** 2).sum()),
        "p_difference_from_mean": mean_test(gain, out["ticker"], week_of(out["reaction_day"])).get("p_clustered"),
    }
