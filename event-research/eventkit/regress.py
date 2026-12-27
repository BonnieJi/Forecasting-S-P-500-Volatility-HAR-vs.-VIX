"""Method A: linear estimate of the subsequent 5-day abnormal return.

Features are measured at the close of the first session that traded on the news.
The target starts at the next open, so the observed reaction is not inside Y.
"""
import numpy as np
import pandas as pd

from eventkit import inference, market

FEATURES = [
    "reaction_abn",
    "sector_abn",
    "log_volume_ratio",
    "log_adv",
    "prior_vol",
    "runup_abn",
    "days_since_prior",
]
# What the announcement said. Tested as an addition, not used by the strategies.
FUNDAMENTALS = [
    "revenue_yoy_pct",
    "operating_margin_change_bps",
    "revenue_vs_own_guidance_pct",
    "guided_next_quarter_growth_pct",
    "guidance_sign",
    "event_novelty",
]
CARRY = ["event_id", "stage", "available_at", "session_bucket", "economic_label"] + FUNDAMENTALS
TRAIN_END = "2025-09-30"
HORIZON = 5


def _wide(prices, field):
    return prices.pivot(index="date", columns="ticker", values=field).sort_index()


def _session_after(index, day):
    later = index[index > day]
    if len(later) == 0:
        return None
    return later[0]


def _prior_session(index, day):
    earlier = index[index < day]
    if len(earlier) == 0:
        return None
    return earlier[-1]


def build_panel(events, prices, universe):
    close = _wide(prices, "close")
    volume = _wide(prices, "volume")
    niche = dict(zip(universe.ticker, universe.niche))
    role = dict(zip(universe.ticker, universe.role))
    rows = []
    history = {}
    # Stale events are dropped: the measured session would not be the reaction to the news.
    ordered = events[~events["stale"]].sort_values(["reaction_session", "accepted_at"])
    for ev in ordered.itertuples(index=False):
        reaction = ev.reaction_session
        if pd.isna(reaction) or ev.ticker not in close.columns:
            continue
        prior = _prior_session(close.index, reaction)
        entry = _session_after(close.index, reaction)
        if prior is None or entry is None:
            continue
        if reaction not in close.index or prior not in close.index:
            continue
        stock_prev = close.at[prior, ev.ticker]
        stock_rx = close.at[reaction, ev.ticker]
        spy_prev = close.at[prior, "SPY"]
        spy_rx = close.at[reaction, "SPY"]
        if min(stock_prev, stock_rx, spy_prev, spy_rx) <= 0:
            continue
        reaction_abn = (stock_rx / stock_prev - 1) - (spy_rx / spy_prev - 1)
        group = "cloud" if role.get(ev.ticker) == "cloud buyer" else niche.get(ev.ticker)
        peers = []
        for peer, peer_niche in niche.items():
            peer_group = "cloud" if role.get(peer) == "cloud buyer" else peer_niche
            if peer_group == group and peer != ev.ticker and peer in close.columns:
                peers.append(peer)
        peer_rets = []
        for peer in peers:
            a, b = close.at[prior, peer], close.at[reaction, peer]
            if pd.notna(a) and pd.notna(b) and a > 0:
                peer_rets.append(b / a - 1)
        if not peer_rets:
            continue
        sector_abn = float(np.mean(peer_rets) - (spy_rx / spy_prev - 1))
        vol_hist = volume[ev.ticker].loc[:prior].tail(20)
        if len(vol_hist) < 10 or vol_hist.mean() <= 0:
            continue
        vol_rx = volume.at[reaction, ev.ticker]
        if not np.isfinite(vol_rx) or vol_rx <= 0:
            continue
        liq = market.liquidity(prices, ev.ticker, prior)
        run_start = close.index[close.index < prior]
        if len(run_start) < 20:
            continue
        run_day = run_start[-20]
        runup = (close.at[prior, ev.ticker] / close.at[run_day, ev.ticker] - 1) - (
            close.at[prior, "SPY"] / close.at[run_day, "SPY"] - 1
        )
        prev_dates = history.get(ev.ticker, [])
        days_since = (reaction - prev_dates[-1]).days if prev_dates else np.nan
        history.setdefault(ev.ticker, []).append(reaction)
        target = market.abnormal(prices, ev.ticker, entry, HORIZON)
        exit_loc = close.index.get_loc(entry) + HORIZON
        rows.append({
            "ticker": ev.ticker,
            "accepted_at": ev.accepted_at,
            **{name: getattr(ev, name) for name in CARRY},
            "reaction_day": str(reaction.date()),
            "entry": str(entry.date()),
            "exit_day": close.index[exit_loc] if exit_loc < len(close.index) else pd.NaT,
            "niche": niche.get(ev.ticker),
            "role": role.get(ev.ticker),
            "reaction_abn": reaction_abn,
            "sector_abn": sector_abn,
            "log_volume_ratio": float(np.log(vol_rx / vol_hist.mean())),
            "log_adv": float(np.log(liq["adv"])) if np.isfinite(liq["adv"]) and liq["adv"] > 0 else np.nan,
            "prior_vol": liq["vol"],
            "runup_abn": runup,
            "days_since_prior": days_since,
            "y_abn_5": target,
        })
    return pd.DataFrame(rows)


def _design(frame):
    clean = frame.dropna(subset=FEATURES + ["y_abn_5"]).copy()
    x = clean[FEATURES].to_numpy(dtype=float)
    y = clean["y_abn_5"].to_numpy(dtype=float)
    x = np.column_stack([np.ones(len(clean)), x])
    return clean, x, y


def _cluster_se(x, resid, groups):
    xtx_inv = np.linalg.pinv(x.T @ x)
    meat = np.zeros((x.shape[1], x.shape[1]))
    labels = pd.Series(groups).to_numpy()
    for label in pd.unique(labels):
        idx = labels == label
        score = x[idx].T @ resid[idx]
        meat += np.outer(score, score)
    n, k = x.shape
    g = len(pd.unique(labels))
    if g < 2 or n <= k:
        return np.full(k, np.nan)
    scale = (g / (g - 1)) * ((n - 1) / (n - k))
    cov = scale * xtx_inv @ meat @ xtx_inv
    return np.sqrt(np.clip(np.diag(cov), 0, None))


def fit(frame):
    clean, x, y = _design(frame)
    if len(clean) < len(FEATURES) + 8:
        return {"n": int(len(clean)), "error": "not enough complete rows"}
    beta, *_ = np.linalg.lstsq(x, y, rcond=None)
    fitted = np.sum(x * beta, axis=1)
    resid = y - fitted
    se = _cluster_se(x, resid, clean["ticker"])
    names = ["intercept"] + FEATURES
    coefs = []
    for name, b, s in zip(names, beta, se):
        tstat = float(b / s) if np.isfinite(s) and s > 0 else None
        coefs.append({
            "name": name,
            "coef": float(b),
            "se": None if not np.isfinite(s) else float(s),
            "t": tstat,
        })
    ss_tot = float(((y - y.mean()) ** 2).sum())
    ss_res = float((resid ** 2).sum())
    r2 = 1 - ss_res / ss_tot if ss_tot else None
    n, k = x.shape
    adj = 1 - (1 - r2) * (n - 1) / (n - k) if r2 is not None and n > k else None
    return {
        "n": int(n),
        "r2": r2,
        "adj_r2": adj,
        "resid_mean": float(resid.mean()),
        "resid_std": float(resid.std(ddof=1)),
        "y_mean": float(y.mean()),
        "coefficients": coefs,
        "beta": beta,
    }


def predict(fit_result, frame):
    clean, x, y = _design(frame)
    if "beta" not in fit_result or clean.empty:
        return {"n": int(len(clean))}
    pred = np.sum(x * fit_result["beta"], axis=1)
    err = y - pred
    base = np.full_like(y, fit_result["y_mean"])
    corr = float(np.corrcoef(pred, y)[0, 1]) if len(y) > 2 and pred.std() > 0 and y.std() > 0 else None
    return {
        "n": int(len(y)),
        "corr": corr,
        "rmse": float(np.sqrt(np.mean(err ** 2))),
        "rmse_baseline": float(np.sqrt(np.mean((y - base) ** 2))),
        "mean_actual": float(y.mean()),
        "mean_predicted": float(pred.mean()),
    }


def public_fit(result):
    out = {k: v for k, v in result.items() if k != "beta"}
    return out


def validation(panel):
    """Forward-only tests, with and without the announcement's own numbers."""
    clean = panel.dropna(subset=["y_abn_5", "exit_day"]).copy()
    out = {}
    for label, features in (("market_features", FEATURES), ("plus_fundamentals", FEATURES + FUNDAMENTALS)):
        out[label] = {
            "later_quarters": inference.validate(clean, features, "y_abn_5", "2025Q1"),
            "later_quarters_unseen_companies": inference.validate(
                clean, features, "y_abn_5", "2025Q1", hold_out_companies=True),
        }
    return out


def run(events, prices, universe):
    panel = build_panel(events, prices, universe)
    panel["reaction_day"] = pd.to_datetime(panel["reaction_day"])
    panel[FUNDAMENTALS] = panel[FUNDAMENTALS].apply(pd.to_numeric)
    # A training outcome must be complete before the test period starts.
    train = panel[panel.exit_day <= TRAIN_END]
    test = panel[panel.reaction_day > TRAIN_END]
    full = fit(panel)
    trained = fit(train)
    later = fit(test)
    chips = panel[(panel.niche == "semiconductor") & (panel.role != "cloud buyer")]
    return {
        "target": "5-day abnormal return versus SPY, from the open after the reaction session",
        "information_set": "Close of the first session after the SEC acceptance date",
        "train_end": TRAIN_END,
        "features": FEATURES,
        "missing_from_example": [
            "order-increase event type",
            "dollar magnitude of the order",
            "30-minute market reaction",
            "intraday volume",
            "earnings surprise versus analyst consensus (no licensed source connected)",
        ],
        "n_panel": int(len(panel)),
        "full_sample": public_fit(full),
        "train": public_fit(trained),
        "test_refit": public_fit(later),
        "test_forecast": predict(trained, test),
        "semiconductor": public_fit(fit(chips)),
        "validation": validation(panel),
        "panel": panel,
    }
