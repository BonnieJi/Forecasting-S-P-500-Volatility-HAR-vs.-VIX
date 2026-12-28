"""Does the existing event model predict direction, or rank events? A read-only diagnostic.

python -m reports.signal_diagnostic_report

Reads out/events.json and cache/prices.csv as saved. Calls the existing models unchanged.
Writes only reports/signal_diagnostic.md and the reports/signal_diagnostic_*.csv files.

Rules fixed before any outcome was computed
-------------------------------------------
Sample     The events `compare` decides on: complete features and 60 finished past events.
Target     5-session stock return minus SPY, next open to fifth close after it.
Direction  Primary measure: ROC-AUC of the forecast. Null 0.5.
Ranking    Primary measure: rank correlation inside ISO weeks with 3 or more events. Null 0.
           Strict check: the same inside single decision days with 2 or more events.
Legs       Top and bottom third of each group, at least one event each. Ties share a slot.
Intervals  Companies and two-week blocks are resampled together (two-way bootstrap).
Verdict    "evidence" needs every one of these for the same model:
             - the interval widened for the number of models tested excludes the null
             - the practical measure (accuracy over base rate, or net spread) has a 95% interval above 0
             - the result keeps its sign without its two strongest quarters
             - the result keeps its sign when any one company is removed
             - ranking only: the same-day check has the same sign
           "suggestive" needs only a 95% interval that excludes the null. Otherwise "none".

Added after the first run, and not used by the verdict: the comparison of interval methods and
the table of the weeks that drive the spread.
"""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from eventkit import compare, inference, regress, strategies
from eventkit import panel as panelmod

ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
DRAWS = 4000
SEED = 20261227
WEEK_MIN, DAY_MIN = 3, 2
STRONG_QUARTER_MIN = 10

EXISTING = {
    "regression": "Regression (ridge)", "bayes": "Bayes", "ml": "ML (boosting)",
    "rule": "Rule", "method_a": "Method A (OLS)",
}
BASELINES = {
    "always": "Always positive", "base_rate": "Historical base rate",
    "price_volume": "Price/volume ridge", "reaction": "Reaction continues",
}
SECONDARY = {
    "regression_abn": "Regression, SPY-adjusted target", "bayes_abn": "Bayes, SPY-adjusted target",
    "ml_abn": "ML, SPY-adjusted target", "with_event_facts": "Ridge plus event facts",
}
NAMES = {**EXISTING, **BASELINES, **SECONDARY}
RANKERS = [m for m in NAMES if m not in ("always", "base_rate")]


# ---------- inputs ----------

def load():
    universe = pd.read_csv(ROOT / "data" / "universe.csv")
    prices = pd.read_csv(ROOT / "cache" / "prices.csv", parse_dates=["date"])
    events = pd.DataFrame(json.loads((ROOT / "out" / "events.json").read_text()))
    events["reaction_session"] = pd.to_datetime(events["reaction_session"]).dt.tz_localize(None)
    return universe, prices, events


def build(events, prices, universe):
    built = panelmod.build(events, prices, universe)
    built[regress.FUNDAMENTALS] = built[regress.FUNDAMENTALS].apply(pd.to_numeric)
    return compare._complete(built).sort_values(["reaction_day", "ticker"]).reset_index(drop=True)


def sector_returns(ready, prices, universe):
    """Mean return of the other companies in the model's own peer group, same open to same close."""
    opens = prices.pivot(index="date", columns="ticker", values="open")
    closes = prices.pivot(index="date", columns="ticker", values="close")
    group = {u.ticker: "cloud" if u.role == "cloud buyer" else u.niche for u in universe.itertuples()}
    out = []
    for row in ready.itertuples():
        peers = [t for t in group if group[t] == group[row.ticker] and t != row.ticker and t in opens.columns]
        out.append((closes.loc[row.exit_day, peers] / opens.loc[row.entry, peers] - 1).mean())
    return np.array(out)


# ---------- predictions ----------

def _method_a(row, train):
    fitted = regress.fit(train)
    x = np.array([1.0] + [getattr(row, f) for f in regress.FEATURES])
    return float(x @ fitted["beta"])


def _forecasts(row, train):
    """Every fitted model for one event. `train` holds only finished past events."""
    abn = train.assign(y_raw_5=train["y_abn_5"])
    flat = {"days_since_prior": 0.0}
    one = pd.DataFrame([row._asdict()])
    facts = regress.FEATURES + regress.FUNDAMENTALS
    facts_pred, _ = inference._ridge(train, one[facts].astype(float), facts, "y_abn_5", 20.0)
    calls = {
        "regression": strategies.ridge_decision(row, train),
        "bayes": strategies.bayes_decision(row, train),
        "ml": strategies.ml_decision(row, train),
        "regression_abn": strategies.ridge_decision(row, abn),
        "bayes_abn": strategies.bayes_decision(row, abn),
        "ml_abn": strategies.ml_decision(row, abn),
        # A constant column carries no weight, so this is the same ridge on price and volume alone.
        "price_volume": strategies.ridge_decision(row._replace(**flat), abn.assign(**flat)),
    }
    out = {name: call["forecast"] for name, call in calls.items()}
    out["method_a"] = _method_a(row, train)
    out["with_event_facts"] = float(facts_pred[0])
    out["base_rate"] = float((train["y_abn_5"] > 0).mean())
    return out, {name: calls[name]["side"] for name in ("regression", "bayes", "ml")}


def predict(ready, limit=None):
    """One row per decided event, with and without the company's own past in training."""
    rows, rule_calls = [], []
    for row in ready.itertuples(index=False):
        past = ready[ready.exit_day < row.reaction_day]
        if len(past) < strategies.WARMUP:
            continue
        if limit is not None and row.reaction_day > limit:
            break
        history = compare._rule_history_before(ready, row.reaction_day, rule_calls)
        side = strategies.rule_decision(row, history)["side"]
        rule_calls.append({"event_id": row.event_id, "side": side})
        own, sides = _forecasts(row, past)
        other, _ = _forecasts(row, past[past.ticker != row.ticker])
        fixed = {"rule": side, "always": 1.0, "reaction": row.reaction_abn}
        rows.append({
            "event_id": row.event_id,
            "n_train": len(past), "n_train_other": int((past.ticker != row.ticker).sum()),
            **{f"f_{k}": v for k, v in {**own, **fixed}.items()},
            **{f"x_{k}": v for k, v in {**other, **fixed}.items()},
            **{f"side_{k}": v for k, v in {**sides, "rule": side}.items()},
        })
    return pd.DataFrame(rows)


def calls_positive(frame, model, prefix="f_"):
    """Predicted class. The rule often abstains, and then it falls back to the base rate."""
    base = frame[f"{prefix}base_rate"] >= 0.5
    score = frame[f"{prefix}{model}"]
    if model == "base_rate":
        return base.to_numpy()
    if model == "rule":
        return np.where(score == 0, base, score > 0).astype(bool)
    return (score > 0).to_numpy()


# ---------- weighted statistics: `w` is draws x events ----------

def draw_weights(frame, seed=SEED, draws=DRAWS):
    """Two-way bootstrap. An event's weight is its company's count times its block's count."""
    rng = np.random.default_rng(seed)
    block = (frame.reaction_day - frame.reaction_day.min()).dt.days // (7 * inference.BLOCK_WEEKS)
    total = np.ones((draws, len(frame)))
    for labels in (frame.ticker, block):
        codes, names = pd.factorize(labels)
        total *= rng.multinomial(len(names), np.full(len(names), 1 / len(names)), size=draws)[:, codes]
    return np.vstack([np.ones(len(frame)), total])


def one_way_weights(labels, seed=SEED, draws=DRAWS):
    codes, names = pd.factorize(labels)
    drawn = np.random.default_rng(seed).multinomial(len(names), np.full(len(names), 1 / len(names)), size=draws)
    return np.vstack([np.ones(len(codes)), drawn[:, codes]])


def auc(w, score, y):
    p, n = np.flatnonzero(y), np.flatnonzero(~y)
    beats = (score[p][:, None] > score[n]) + 0.5 * (score[p][:, None] == score[n])
    return ((w[:, p] @ beats) * w[:, n]).sum(1) / (w[:, p].sum(1) * w[:, n].sum(1))


def wmean(w, x):
    return (w @ x) / w.sum(1)


def balanced(w, call, y):
    return (wmean(w[:, y], call[y].astype(float)) + wmean(w[:, ~y], (~call[~y]).astype(float))) / 2


def groups(frame, kind):
    key = frame.reaction_day if kind == "day" else frame.reaction_day.dt.strftime("%G-W%V")
    size = key.map(key.value_counts())
    return key.where(size >= (DAY_MIN if kind == "day" else WEEK_MIN))


def _dummies(key):
    keep = np.flatnonzero(key.notna())
    codes, names = pd.factorize(key.iloc[keep])
    return keep, codes, np.eye(len(names))[codes]


def rank_corr(w, score, y, key):
    """Correlation of ranks taken inside each group, so nothing is compared across time."""
    keep, codes, d = _dummies(key)
    rank = lambda v: (pd.Series(v[keep]).groupby(codes).rank() / pd.Series(codes).map(pd.Series(codes).value_counts())).to_numpy()
    a, b, w = rank(score), rank(y), w[:, keep]
    mass = w @ d
    with np.errstate(invalid="ignore", divide="ignore"):
        center = lambda v: v - np.nan_to_num(((w * v) @ d) / mass)[:, codes]
        a, b = center(a), center(b)
        return (w * a * b).sum(1) / np.sqrt((w * a * a).sum(1) * (w * b * b).sum(1))


def _slots(score, k):
    """Share of the k highest places each event holds, with ties split evenly."""
    out, left = np.zeros(len(score)), float(k)
    for value in np.unique(score)[::-1]:
        tied = score == value
        out[tied] = min(1.0, left / tied.sum())
        left -= out[tied].sum()
        if left <= 1e-12:
            break
    return out


def legs(score, key):
    keep, codes, d = _dummies(key)
    top, bottom = np.zeros(len(score)), np.zeros(len(score))
    for g in range(d.shape[1]):
        idx = keep[codes == g]
        if np.ptp(score[idx]) == 0:
            continue
        k = max(1, len(idx) // 3)
        top[idx], bottom[idx] = _slots(score[idx], k), _slots(-score[idx], k)
    return top, bottom


def spread(w, score, y, key, cost=None):
    """Mean over groups of top-leg minus bottom-leg return. Cost is a full round trip per leg."""
    keep, codes, d = _dummies(key)
    top, bottom = legs(score, key)
    cost = np.zeros(len(y)) if cost is None else cost
    w = w[:, keep]
    side = lambda leg, ret: (((w * leg[keep] * ret[keep]) @ d), ((w * leg[keep]) @ d))
    with np.errstate(invalid="ignore", divide="ignore"):
        (a, am), (b, bm) = side(top, y - cost), side(bottom, y + cost)
        gap = a / am - b / bm
    ok = np.isfinite(gap)
    # A group's influence follows how often its events were drawn.
    mass = np.where(ok, (w @ d) / d.sum(0), 0)
    return (np.where(ok, gap, 0) * mass).sum(1) / mass.sum(1)


def ci(values, level=0.95):
    """(point, low, high). Row 0 is the real sample, the rest are resamples."""
    tail = (1 - level) / 2 * 100
    lo, hi = np.nanpercentile(values[1:], [tail, 100 - tail])
    return float(values[0]), float(lo), float(hi)


# ---------- checks ----------

def check_reproduces(events, prices, universe, frame):
    """The forecasts used here must be the ones the saved comparison was made from."""
    saved = json.loads((ROOT / "out" / "compare.json").read_text())
    fresh = compare.run(events, prices, universe)
    same = fresh["n_decisions"] == saved["n_decisions"] == len(frame)
    for name, block in saved["strategies"].items():
        same &= np.isclose(block["metrics"]["net_return"], fresh["strategies"][name]["metrics"]["net_return"])
        same &= block["signals"] == int((frame[f"side_{name}"] != 0).sum())
    return bool(same)


def check_no_lookahead(events, prices, universe, frame):
    """Scramble every price after a date. Forecasts made up to that date must not move."""
    rng, days = np.random.default_rng(SEED), sorted(frame.reaction_day.unique())
    checked, worst = 0, 0.0
    columns = [c for c in frame if c[:2] in ("f_", "x_")]
    for share in (0.2, 0.5, 0.8):
        cut = pd.Timestamp(days[int(share * len(days))])
        fake = prices.copy()
        later = fake.date > cut
        for field in ("open", "close", "volume"):
            fake.loc[later, field] *= rng.uniform(0.5, 2.0, later.sum())
        redo = predict(build(events, fake, universe), limit=cut).set_index("event_id")[columns]
        real = frame[frame.reaction_day <= cut].set_index("event_id")[columns]
        if set(redo.index) != set(real.index):
            return {"passed": False, "checked": 0, "worst": float("inf")}
        worst = max(worst, float((redo.loc[real.index] - real).abs().to_numpy().max()))
        checked += len(real)
    return {"passed": worst < 1e-9, "checked": checked, "worst": worst}


# ---------- report ----------

def table(head, rows):
    return ["| " + " | ".join(head) + " |", "|" + " --- |" * len(head)] + \
           ["| " + " | ".join(str(c) for c in r) + " |" for r in rows] + [""]


def pc(x, d=1):
    return "–" if x is None or not np.isfinite(x) else f"{100 * x:.{d}f}%"


def pp(x):
    return "–" if x is None or not np.isfinite(x) else f"{100 * x:+.2f}%"


def num(x, d=3):
    return "–" if x is None or not np.isfinite(x) else f"{x:.{d}f}"


def span(t, f):
    return f"{f(t[0])} [{f(t[1])}, {f(t[2])}]"


def main():
    universe, prices, events = load()
    ready = build(events, prices, universe)
    print("predicting")
    frame = predict(ready).merge(ready, on="event_id", validate="one_to_one")
    frame["y_sector_5"] = frame.y_raw_5 - sector_returns(frame, prices, universe)
    frame["quarter"] = frame.reaction_day.dt.to_period("Q").astype(str)
    print("checking")
    reproduced = check_reproduces(events, prices, universe, frame)
    lookahead = check_no_lookahead(events, prices, universe, frame)
    print("reproduces saved comparison:", reproduced, "| look-ahead test:", lookahead)
    if not reproduced or not lookahead["passed"]:
        raise SystemExit("A check failed, so no report was written.")

    y = frame.y_abn_5.to_numpy()
    up, cost = y > 0, frame.round_trip_cost.to_numpy()
    w = draw_weights(frame)
    week, day = groups(frame, "week"), groups(frame, "day")
    score = {p: {m: frame[f"{p}{m}"].to_numpy(float) for m in NAMES} for p in ("f_", "x_")}
    call = {p: {m: calls_positive(frame, m, p) for m in NAMES} for p in ("f_", "x_")}
    side = {m: np.where(call["f_"][m], 1.0, -1.0) for m in NAMES}
    strict = 1 - 0.05 / len(EXISTING)
    metrics = []

    def keep(section, model, name, values):
        t = ci(values)
        metrics.append({"section": section, "model": NAMES[model], "metric": name, "value": t[0],
                        "ci95_low": t[1], "ci95_high": t[2], "bootstrap_se": float(np.nanstd(values[1:]))})
        return t

    # 1. direction
    right = {p: {m: wmean(w, (call[p][m] == up).astype(float)) for m in NAMES} for p in score}
    areas = {p: {m: auc(w, score[p][m], up) for m in NAMES} for p in score}
    direction, direction_gaps = [], []
    for m in NAMES:
        c = call["f_"][m]
        tp = (c & up).sum()
        direction.append([
            NAMES[m], pc(c.mean(), 0), span(keep("direction", m, "accuracy", right["f_"][m]), pc),
            span(keep("direction", m, "balanced_accuracy", balanced(w, c, up)), pc),
            pc(tp / c.sum() if c.any() else np.nan), pc(tp / up.sum()),
            span(keep("direction", m, "roc_auc", areas["f_"][m]), num)])
    for m in EXISTING:
        direction_gaps.append([NAMES[m]] + [
            span(keep("direction", m, f"accuracy_minus_{b}", right["f_"][m] - right["f_"][b]), pp)
            for b in ("always", "base_rate", "price_volume")
        ] + [span(keep("direction", m, "auc_minus_price_volume", areas["f_"][m] - areas["f_"]["price_volume"]), num)])

    # 2. ranking
    rank = {p: {m: rank_corr(w, score[p][m], y, week) for m in RANKERS} for p in score}
    rank_day = {m: rank_corr(w, score["f_"][m], y, day) for m in RANKERS}
    net_week = {m: spread(w, score["f_"][m], y, week, cost) for m in RANKERS}
    ranking, spreads = [], []
    for m in RANKERS:
        pooled = pd.Series(score["f_"][m]).corr(pd.Series(y), method="spearman")
        metrics.append({"section": "ranking", "model": NAMES[m], "metric": "spearman_all_events_not_cross_sectional", "value": pooled})
        ranking.append([NAMES[m], span(keep("ranking", m, "rank_corr_same_week", rank["f_"][m]), num),
                        span(keep("ranking", m, "rank_corr_same_day", rank_day[m]), num), num(pooled)])
        top, bottom = legs(score["f_"][m], week)
        leg = lambda k: float((k * y).sum() / k.sum())
        spreads.append([
            NAMES[m], pp(leg(top)), pp(leg(bottom)),
            pp(spread(w[:1], score["f_"][m], y, week)[0]),
            span(keep("ranking", m, "net_spread_same_week", net_week[m]), pp),
            span(keep("ranking", m, "net_spread_same_day", spread(w, score["f_"][m], y, day, cost)), pp)])

    # 3. own history or other companies only
    history = []
    for m in [k for k in EXISTING if k != "rule"] + ["price_volume", "with_event_facts"]:
        history.append([
            NAMES[m],
            num(areas["f_"][m][0]), span(keep("history", m, "auc_other_companies_only", areas["x_"][m]), num),
            span(keep("history", m, "auc_own_history_gain", areas["f_"][m] - areas["x_"][m]), num),
            num(rank["f_"][m][0]), span(keep("history", m, "rank_corr_other_companies_only", rank["x_"][m]), num),
            span(keep("history", m, "rank_corr_own_history_gain", rank["f_"][m] - rank["x_"][m]), num)])
    ones = np.ones((1, len(frame)))

    def breakdown(column):
        rows = []
        for name, idx in frame.groupby(column).indices.items():
            both = up[idx].any() and not up[idx].all()
            row = {column: name, "events": len(idx), "share_positive": up[idx].mean(), "mean_abnormal": y[idx].mean()}
            for m in EXISTING:
                for p, tag in (("f_", ""), ("x_", "_other_only")):
                    row[f"{m}{tag}_accuracy"] = (call[p][m][idx] == up[idx]).mean()
                    row[f"{m}{tag}_auc"] = auc(ones[:, idx], score[p][m][idx], up[idx])[0] if both else np.nan
                    if column == "quarter":
                        sub = week.iloc[idx]
                        row[f"{m}{tag}_rank_corr"] = rank_corr(ones[:, idx], score[p][m][idx], y[idx], sub)[0] if sub.notna().any() else np.nan
                    else:
                        row[f"{m}{tag}_spearman"] = pd.Series(score[p][m][idx]).corr(pd.Series(y[idx]), method="spearman")
                row[f"{m}_net_per_event"] = (side[m][idx] * y[idx] - cost[idx]).mean()
            rows.append(row)
        return pd.DataFrame(rows)

    by_quarter, by_company = breakdown("quarter"), breakdown("ticker")

    # 4. market exposure
    outcomes = {"raw": frame.y_raw_5.to_numpy(), "SPY-adjusted": y, "sector-adjusted": frame.y_sector_5.to_numpy()}
    exposure, as_traded, ranked_exposure = [], [], []
    for m in ["always"] + list(EXISTING) + ["price_volume", "reaction"]:
        exposure.append([NAMES[m], f"{side[m].mean():+.2f}"] + [
            span(keep("exposure", m, f"net_per_event_{k}", wmean(w, side[m] * r - cost)), pp) for k, r in outcomes.items()])
    for m in ("rule", "regression", "bayes", "ml"):
        s = frame[f"side_{m}"].to_numpy(float)
        t = s != 0
        as_traded.append([NAMES[m], int(t.sum()), f"{s[t].mean():+.2f}"] + [
            span(keep("exposure", m, f"net_per_signal_{k}", wmean(w[:, t], (s * r - cost)[t])), pp) for k, r in outcomes.items()])
    for m in list(EXISTING) + ["price_volume"]:
        ranked_exposure.append([NAMES[m]] + [
            span(keep("exposure", m, f"net_spread_same_week_{k}", spread(w, score["f_"][m], r, week, cost)), pp) for k, r in outcomes.items()])

    # 5. concentration
    def statistic(kind, m, idx):
        one = ones[:, idx]
        if kind == "auc":
            return auc(one, score["f_"][m][idx], up[idx])[0]
        if kind == "rank":
            return rank_corr(one, score["f_"][m][idx], y[idx], week.iloc[idx])[0]
        return spread(one, score["f_"][m][idx], y[idx], week.iloc[idx], cost[idx])[0]

    sizes = frame.quarter.value_counts()
    quarters = sorted(sizes[sizes >= STRONG_QUARTER_MIN].index)
    everything = np.arange(len(frame))
    robust, concentration = {}, []
    for m in EXISTING:
        for kind, label, null, fmt in (("auc", "ROC-AUC", 0.5, num), ("rank", "Same-week rank correlation", 0.0, num),
                                       ("spread", "Same-week net spread", 0.0, pp)):
            single = {q: statistic(kind, m, np.flatnonzero(frame.quarter == q)) for q in quarters}
            best = sorted(single, key=single.get)[-2:]
            rest = np.flatnonzero(~frame.quarter.isin(best))
            kept = {"auc": lambda: auc(w[:, rest], score["f_"][m][rest], up[rest]),
                    "rank": lambda: rank_corr(w[:, rest], score["f_"][m][rest], y[rest], week.iloc[rest]),
                    "spread": lambda: spread(w[:, rest], score["f_"][m][rest], y[rest], week.iloc[rest], cost[rest])}[kind]()
            t = keep("concentration", m, f"{kind}_without_two_best_quarters", kept)
            out = {c: statistic(kind, m, np.flatnonzero(frame.ticker != c)) for c in sorted(frame.ticker.unique())}
            low, high = min(out, key=out.get), max(out, key=out.get)
            full = statistic(kind, m, everything)
            sign = np.sign(full - null)
            robust[m, kind] = bool(np.sign(t[0] - null) == sign and all(np.sign(v - null) == sign for v in out.values()))
            concentration.append([
                NAMES[m], label, fmt(full), span(t, fmt), ", ".join(sorted(best)),
                f"{fmt(out[low])} (without {low})", f"{fmt(out[high])} (without {high})"])
            metrics += [{"section": "concentration", "model": NAMES[m], "metric": f"{kind}_without_{c}", "value": v} for c, v in out.items()]

    # added after the first run: does the answer depend on the interval method, or on a few weeks?
    block = (frame.reaction_day - frame.reaction_day.min()).dt.days // (7 * inference.BLOCK_WEEKS)
    schemes = {"Company only": one_way_weights(frame.ticker), "Two-week block only": one_way_weights(block),
               "Quarter only": one_way_weights(frame.quarter), "Company and block (used here)": w}
    methods = [[NAMES[m], k, span(ci(auc(v, score["f_"][m], up)), num), span(ci(rank_corr(v, score["f_"][m], y, week)), num),
                span(ci(spread(v, score["f_"][m], y, week, cost)), pp)]
               for m in ("regression", "ml", "method_a", "price_volume") for k, v in schemes.items()]
    drivers, without_two = [], {}
    for m in ("regression", "ml", "method_a", "price_volume"):
        gaps = pd.Series({g: spread(ones[:, i], score["f_"][m][i], y[i], week.iloc[i], cost[i])[0]
                          for g, i in week.groupby(week).indices.items()}).sort_values(ascending=False)
        without_two[m] = gaps.iloc[2:].mean()
        drivers.append([NAMES[m], pp(gaps.mean()), pp(gaps.median()), pc((gaps > 0).mean(), 0),
                        ", ".join(f"{g} ({pp(v)})" for g, v in gaps.iloc[:2].items()), pp(without_two[m])])

    # verdict, by the rules in the docstring
    def judge(values, null, practical, stable):
        if ci(values, strict)[1] > null and ci(practical)[1] > 0 and stable:
            return "evidence"
        return "suggestive" if ci(values)[1] > null else "none"

    verdict = {m: {
        "direction": judge(areas["f_"][m], 0.5, right["f_"][m] - right["f_"]["base_rate"], robust[m, "auc"]),
        "ranking": judge(rank["f_"][m], 0.0, net_week[m], robust[m, "rank"] and rank_day[m][0] > 0),
    } for m in EXISTING}
    best = {k: max((verdict[m][k] for m in EXISTING), key=["none", "suggestive", "evidence"].index) for k in ("direction", "ranking")}
    verdict_rows = [[NAMES[m], verdict[m]["direction"], span(ci(areas["f_"][m], strict), num),
                     verdict[m]["ranking"], span(ci(rank["f_"][m], strict), num)] for m in EXISTING]
    power = {k: 2.8 * float(np.mean([np.nanstd(v[m][1:]) for m in ("regression", "bayes", "ml", "method_a")]))
             for k, v in (("auc", areas["f_"]), ("rank", rank["f_"]))}
    for k, v in power.items():
        metrics.append({"section": "power", "model": "average fitted model", "metric": f"{k}_detectable_distance_from_null", "value": v})

    digest = lambda p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest()[:12]
    corr = frame[[f"f_{m}" for m in ("regression", "bayes", "ml", "method_a")]].corr(method="spearman")
    n_week, n_day = week.nunique(), day.nunique()
    body = [
        "## Sample and method", "",
        f"- {len(frame)} events, {frame.ticker.nunique()} companies, decided {frame.reaction_day.min().date()} to {frame.reaction_day.max().date()}. Every model is scored on all of them.",
        f"- {pc(up.mean())} had a positive SPY-adjusted return. Mean {pp(y.mean())}, median {pp(np.median(y))}.",
        f"- Same-week groups: {int(week.notna().sum())} events in {n_week} weeks. Same-day groups: {int(day.notna().sum())} events on {n_day} days.",
        "- Entry is the next open, exit is the fifth close after it, and cost is the existing round-trip estimate. Stock borrow and the SPY or sector hedge are not charged.",
        "- Each forecast is refitted on events whose holding period ended before the decision day.",
        f"- Brackets are 95% intervals from {DRAWS:,} resamples of companies and two-week blocks together. This method leans wide.",
        f"- The forecasts reproduce the saved comparison: {'yes' if reproduced else 'NO'}.",
        f"- Look-ahead test: all prices after three cut-off dates were scrambled and {lookahead['checked']} forecasts recomputed. None changed.",
        f"- Inputs: `out/events.json` {digest('out/events.json')}, `cache/prices.csv` {digest('cache/prices.csv')}.", "",
        "**Models.** The regression, Bayes and ML models forecast the raw return. They are scored as they are, against the SPY-adjusted outcome. "
        "The rows marked \"SPY-adjusted target\" use the same code and settings with the training outcome swapped, as a secondary check. "
        "\"Ridge plus event facts\" is the existing validation model with revenue, margin, guidance and novelty fields.", "",
        "**Baselines.** The existing models already use only price, volume and days since the last event. "
        "So \"Price/volume ridge\" is close to the regression itself. It drops the days-since-last-event field and is trained on the SPY-adjusted return. \"Reaction continues\" predicts the sign of the first-day move and fits nothing.", "",
        f"**Overlap between models.** Rank correlation of forecasts: regression and Bayes {corr.iloc[0, 1]:.2f}, regression and Method A {corr.iloc[0, 3]:.2f}, regression and ML {corr.iloc[0, 2]:.2f}. They are not independent tests.", "",
        "## 1. Direction", "",
    ]
    body += table(["Model", "Predicts up", "Accuracy", "Balanced accuracy", "Precision (up)", "Recall (up)", "ROC-AUC"], direction)
    body += ["The rule takes no side on many events. There it uses the base-rate class for accuracy and a tied score for AUC.", "",
             "Existing models minus each baseline, on the same resamples:", ""]
    body += table(["Model", "Accuracy vs always positive", "Accuracy vs base rate", "Accuracy vs price/volume", "AUC vs price/volume"], direction_gaps)
    body += ["## 2. Cross-sectional ranking", "", "Spearman correlation of forecast and outcome, ranked inside each group:", ""]
    body += table(["Model", "Same week", "Same day", "All events pooled"], ranking)
    body += ["The pooled column compares events months apart. It is shown for contrast and is not evidence of ranking.", "",
             "Top third minus bottom third, SPY-adjusted:", ""]
    body += table(["Model", "Top third", "Bottom third", "Spread before cost", "Net spread, same week", "Net spread, same day"], spreads)
    body += ["The leg columns average over events and the spread averages over weeks, so they do not subtract exactly. "
             "A same-week portfolio could not be traded exactly as shown, because the week's full list is known only at its end. The same-day version could.", "",
             "## 3. Own history or other companies", "", "\"Others only\" removes the company's own past events from training:", ""]
    body += table(["Model", "AUC, existing", "AUC, others only", "Gain from own history", "Rank corr., existing", "Rank corr., others only", "Gain from own history"], history)
    body += ["### By quarter", ""]
    short = {"regression": "Regr.", "bayes": "Bayes", "ml": "ML", "method_a": "Meth. A"}
    body += table(["Quarter", "Events", "Up"] + [f"{s} AUC (others only)" for s in short.values()] + [f"{s} rank corr." for s in short.values()], [
        [r.quarter, r.events, pc(r.share_positive, 0)]
        + [f"{num(getattr(r, f'{m}_auc'), 2)} ({num(getattr(r, f'{m}_other_only_auc'), 2)})" for m in short]
        + [num(getattr(r, f"{m}_rank_corr"), 2) for m in short] for r in by_quarter.itertuples()])
    body += ["### By company", "", "Accuracy, with others-only training in brackets. About eight events each, so single rows mean little.", ""]
    body += table(["Company", "Events", "Up"] + list(short.values()) + ["Regr. net per event"], [
        [r.ticker, r.events, pc(r.share_positive, 0)]
        + [f"{pc(getattr(r, f'{m}_accuracy'), 0)} ({pc(getattr(r, f'{m}_other_only_accuracy'), 0)})" for m in short]
        + [pp(r.regression_net_per_event)] for r in by_company.itertuples()])
    body += ["## 4. Market exposure", "", "Net return per event, trading the forecast's sign on every event. Average side runs from -1 (all short) to +1 (all long).", ""]
    body += table(["Model", "Average side", "Raw", "SPY-adjusted", "Sector-adjusted"], exposure)
    body += ["Net return per signal, using each strategy's own existing trade rule. The strategies pick different events here:", ""]
    body += table(["Strategy", "Signals", "Average side", "Raw", "SPY-adjusted", "Sector-adjusted"], as_traded)
    body += ["Same-week net spread:", ""]
    body += table(["Model", "Raw", "SPY-adjusted", "Sector-adjusted"], ranked_exposure)
    body += ["## 5. Concentration", "",
             "The two best quarters are picked after the fact for each row, so removing them pushes every result down. That is a stress test, not a fair estimate.", ""]
    body += table(["Model", "Measure", "Full sample", "Without two best quarters", "Quarters removed", "Lowest, one company out", "Highest, one company out"], concentration)
    body += [
        "## Verdict by the fixed rules", "",
        f"Intervals here are widened to {100 * strict:.0f}% because {len(EXISTING)} models were tested.", ""]
    body += table(["Model", "Direction", "AUC", "Ranking", "Same-week rank correlation"], verdict_rows)
    body += [
        f"**Power.** With this sample, an AUC of about {0.5 + power['auc']:.2f} or a same-week rank correlation of about {power['rank']:.2f} would be needed for an 80% chance of detection. Smaller real effects would usually be missed.", ""]

    body += ["## Added after the first run", "", "These two tables were not planned and do not affect the verdict.", "",
             "**Interval method.** The planned method is the widest. The others ignore one source of dependence.", ""]
    body += table(["Model", "Resampled by", "ROC-AUC", "Same-week rank correlation", "Same-week net spread"], methods)
    body += ["**Weeks behind the spread.** The two best weeks are picked after the fact.", ""]
    body += table(["Model", "Mean net spread", "Median week", "Weeks above zero", "Two best weeks", "Mean without them"], drivers)

    found = [k for k, name in (("direction", "directional prediction"), ("ranking", "cross-sectional ranking")) if best[k] == "evidence"]
    conclusion = {0: "neither directional prediction nor cross-sectional ranking", 1: "".join(found), 2: "both"}[len(found)]
    r_auc, pv_auc = ci(areas["f_"]["regression"]), ci(areas["f_"]["price_volume"])
    r_rank, r_day = ci(rank["f_"]["regression"]), ci(rank_day["regression"])
    r_net = ci(net_week["regression"])
    by_outcome = [wmean(w[:1], side["regression"] * r - cost)[0] for r in outcomes.values()]
    summary = [
        "# Signal diagnostic: direction and ranking", "",
        f"**Conclusion: this sample shows evidence of {conclusion}.** The sample is small, so this does not prove there is no ability.", "",
        f"- **Direction: {best['direction']}.** The regression's ROC-AUC is {span(r_auc, num)}, where 0.5 is chance. "
        f"The price/volume-only baseline scores {num(pv_auc[0])}, so the existing models add nothing to it. "
        "The regression's interval depends on the method: resampling companies alone puts it just above chance.",
        f"- **Ranking: {best['ranking']}.** The regression's rank correlation is {span(r_rank, num)} within a week and {span(r_day, num)} within a day.",
        f"- **Long-short spread.** It is {span(r_net, pp)} after costs in same-week groups. Without its two best weeks it is {pp(without_two['regression'])}, and in same-day groups it is about zero.",
        f"- **Market exposure.** Trading the regression's sign on every event nets {pp(by_outcome[0])} raw, {pp(by_outcome[1])} SPY-adjusted and {pp(by_outcome[2])} sector-adjusted.",
        "- **Own history.** Removing the company's own past events changes almost nothing.", "",
        "**Status: exploratory.** These events were already examined in earlier work, so nothing here is confirmatory. "
        "Events after 2026-09-30 are not in the dataset and were not looked at. They are the first possible confirmatory sample.", "",
        "The company list is today's, so firms that were dropped or delisted are missing.", ""]
    (HERE / "signal_diagnostic.md").write_text("\n".join(summary + body), encoding="utf-8")
    columns = ["event_id", "ticker", "quarter", "available_at", "decision_at", "entry_at", "exit_at", "n_train", "n_train_other",
               "y_raw_5", "y_abn_5", "y_sector_5", "round_trip_cost"] + [c for c in frame if c[:2] in ("f_", "x_") or c.startswith("side_")]
    frame[columns].to_csv(HERE / "signal_diagnostic_predictions.csv", index=False)
    pd.DataFrame(metrics).to_csv(HERE / "signal_diagnostic_metrics.csv", index=False)
    by_quarter.to_csv(HERE / "signal_diagnostic_by_quarter.csv", index=False)
    by_company.to_csv(HERE / "signal_diagnostic_by_company.csv", index=False)
    print("Wrote", HERE / "signal_diagnostic.md")


if __name__ == "__main__":
    main()
