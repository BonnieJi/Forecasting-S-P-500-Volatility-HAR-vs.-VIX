"""Four strategies. Each sees the same feature row and the same completed history."""
import math

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor

FEATURES = [
    "reaction_abn",
    "sector_abn",
    "log_volume_ratio",
    "log_adv",
    "prior_vol",
    "runup_abn",
    "days_since_prior",
    "spy_trend",
    "high_vol",
]
WARMUP = 60
RULE_MOVE = 0.01
RULE_VOLUME = 1.5
BAYES_PROB = 0.60
RIDGE_LAMBDA = 1.0


def _matrix(frame):
    return frame[FEATURES].to_numpy(dtype=float)


def _row_x(row):
    return np.array([getattr(row, name) for name in FEATURES], dtype=float)


def _standardize(train_x, row_x):
    mean = train_x.mean(axis=0)
    std = train_x.std(axis=0)
    std[std < 1e-8] = 1.0
    return (train_x - mean) / std, (row_x - mean) / std


def _phi(z):
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def _side_from_forecast(pred, hurdle):
    if pred > hurdle:
        return 1
    if pred < -hurdle:
        return -1
    return 0


def rule_decision(row, history):
    volume = float(np.exp(row.log_volume_ratio))
    side = 0
    if row.adv >= 20_000_000 and volume >= RULE_VOLUME:
        if row.reaction_abn >= RULE_MOVE and row.reaction_abn > row.sector_abn:
            side = 1
        elif row.reaction_abn <= -RULE_MOVE and row.reaction_abn < row.sector_abn:
            side = -1
    past = history["rule_net"]
    if side != 0 and len(past) >= 10:
        prob = float(np.mean(np.array(past) > 0))
    elif len(history["raw"]) >= 10:
        raw = np.array(history["raw"])
        prob = float(np.mean(raw > row.round_trip_cost)) if side >= 0 else float(np.mean(raw < -row.round_trip_cost))
    else:
        prob = 0.5
    return {"side": side, "forecast": None, "prob": prob, "strategy": "rule"}


def ridge_decision(row, train):
    x = _matrix(train)
    y = train["y_raw_5"].to_numpy(dtype=float)
    xs, xr = _standardize(x, _row_x(row))
    design = np.column_stack([np.ones(len(xs)), xs])
    point = np.concatenate([[1.0], xr])
    penalty = np.eye(design.shape[1]) * RIDGE_LAMBDA
    penalty[0, 0] = 0.0
    beta = np.linalg.solve(design.T @ design + penalty, design.T @ y)
    pred = float(point @ beta)
    resid = y - design @ beta
    sigma = float(resid.std(ddof=1)) if len(resid) > 2 else 0.05
    side = _side_from_forecast(pred, row.round_trip_cost)
    if side == 0:
        prob = 0.5
    else:
        edge = side * pred - row.round_trip_cost
        prob = _phi(edge / max(sigma, 1e-4))
    return {"side": side, "forecast": pred, "prob": prob, "strategy": "regression"}


def bayes_decision(row, train):
    x = _matrix(train)
    y = train["y_raw_5"].to_numpy(dtype=float)
    xs, xr = _standardize(x, _row_x(row))
    design = np.column_stack([np.ones(len(xs)), xs])
    point = np.concatenate([[1.0], xr])
    beta_ols, *_ = np.linalg.lstsq(design, y, rcond=None)
    resid = y - design @ beta_ols
    sigma2 = float(np.var(resid, ddof=1)) if len(resid) > 2 else 0.0025
    sigma2 = max(sigma2, 1e-6)
    prior = np.eye(design.shape[1])
    prior[0, 0] = 1e-6
    precision = design.T @ design / sigma2 + prior
    cov = np.linalg.pinv(precision)
    mean = cov @ (design.T @ y / sigma2)
    pred = float(point @ mean)
    pred_var = float(sigma2 + point @ cov @ point)
    sd = math.sqrt(max(pred_var, 1e-8))
    p_long = 1.0 - _phi((row.round_trip_cost - pred) / sd)
    p_short = _phi((-row.round_trip_cost - pred) / sd)
    side = 0
    prob = 0.5
    if p_long >= BAYES_PROB and p_long >= p_short:
        side, prob = 1, p_long
    elif p_short >= BAYES_PROB:
        side, prob = -1, p_short
    return {"side": side, "forecast": pred, "prob": float(prob), "strategy": "bayes"}


def ml_decision(row, train):
    model = HistGradientBoostingRegressor(
        max_depth=2,
        max_iter=40,
        learning_rate=0.05,
        min_samples_leaf=15,
        random_state=0,
    )
    x = _matrix(train)
    y = train["y_raw_5"].to_numpy(dtype=float)
    model.fit(x, y)
    pred = float(model.predict(_row_x(row).reshape(1, -1))[0])
    fitted = model.predict(x)
    sigma = float(np.std(y - fitted, ddof=1)) if len(y) > 2 else 0.05
    side = _side_from_forecast(pred, row.round_trip_cost)
    if side == 0:
        prob = 0.5
    else:
        edge = side * pred - row.round_trip_cost
        prob = _phi(edge / max(sigma, 1e-4))
    return {"side": side, "forecast": pred, "prob": prob, "strategy": "ml"}


DECIDERS = {
    "rule": rule_decision,
    "regression": ridge_decision,
    "bayes": bayes_decision,
    "ml": ml_decision,
}
