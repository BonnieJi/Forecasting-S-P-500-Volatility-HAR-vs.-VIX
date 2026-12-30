"""Controlled comparison of price/volume/timing and filing-derived information.

Run from event-research:
    python -B -m reports.controlled_model_comparison_report freeze
    python -B -m reports.controlled_model_comparison_report run

`freeze` records the exact configuration, sample and inputs before any model is fitted.
`run` refuses to proceed if those records or inputs changed. Existing files are read only.
Use --out DIR to reproduce the analysis in a different, empty directory.
"""
import sys

sys.dont_write_bytecode = True

import argparse
import hashlib
import json
import math
import platform
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import scipy
import sklearn
from scipy.stats import norm, rankdata
from sklearn.ensemble import HistGradientBoostingRegressor

from eventkit import compare, extract, fundamentals, inference, market, regress, sec, sim, strategies, timing
from eventkit import panel as panelmod
from reports import signal_diagnostic_report as diag

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / "reports" / "controlled_model_comparison"
DEFAULT_REPORT = ROOT / "reports" / "controlled_model_comparison.md"

A = list(strategies.FEATURES)
B = [
    "revenue_yoy_pct", "eps_change",
    "gross_margin", "gross_margin_change_bps",
    "operating_margin", "operating_margin_change_bps",
    "revenue_vs_own_guidance_pct", "guided_next_quarter_growth_pct",
    "full_year_guidance_change_pct", "guidance_sign",
    "order_value_to_revenue",
]
TYPES = [kind for kind, _ in extract.EVENT_RULES]
C = ["event_novelty", "proxy_tone"] + [f"proxy_type_{k}" for k in TYPES]
ORDER = "order_value_to_revenue"
SETS = {
    "A": A,
    "B": B,
    "C": C,
    "D": A + B + C,
    "B_no_orders": [f for f in B if f != ORDER],
    "D_no_orders": [f for f in A + B + C if f != ORDER],
    "AB": A + B,
    "AC": A + C,
    "BC": B + C,
}
SET_NAMES = {
    "A": "A: price, volume and timing",
    "B": "B: filing fundamentals",
    "C": "C: existing qualitative proxies",
    "D": "D: combined A + B + C",
    "B_no_orders": "B without orders (exploratory)",
    "D_no_orders": "D without orders (exploratory)",
    "AB": "A + B (exploratory)",
    "AC": "A + C (exploratory)",
    "BC": "B + C (exploratory)",
}
ARCH = ["ridge", "bayes", "ml"]
ARCH_NAMES = {"ridge": "Ridge", "bayes": "Bayes", "ml": "ML"}
ML_PARAMS = dict(max_depth=2, max_iter=40, learning_rate=0.05, min_samples_leaf=15, random_state=0)
PRIMARY_PAIRS = [("B", "A"), ("C", "A"), ("D", "A"), ("D", "B")]
EXTRA_PAIRS = [
    ("B_no_orders", "A"), ("B", "B_no_orders"),
    ("D_no_orders", "A"), ("D", "D_no_orders"),
    ("AB", "A"), ("AC", "A"), ("D", "AB"), ("BC", "B"), ("D", "AC"),
]
METRICS = ["roc_auc", "same_day_rank_corr", "same_day_net_spread"]
METRIC_NAMES = {
    "roc_auc": "ROC-AUC",
    "same_day_rank_corr": "Same-day rank correlation",
    "same_day_net_spread": "Same-day net long-short spread",
    "accuracy": "Accuracy",
    "balanced_accuracy": "Balanced accuracy",
    "brier": "Brier score",
}
DRAWS = 4000
SEED = 20261227
REFIT_DRAWS = 100
N_PRIMARY = len(PRIMARY_PAIRS) * len(METRICS)
FULL_LEVEL = 1 - 0.05 / N_PRIMARY


def model_plan():
    plan = []
    for arch in ARCH:
        for s in SETS:
            if arch != "ridge" and s in ("AB", "AC", "BC"):
                continue
            role = "primary" if arch == "ridge" and s in ("A", "B", "C", "D") else (
                "secondary" if s in ("A", "B", "C", "D") else "exploratory")
            plan.append(dict(id=f"{arch}_{s}", arch=arch, set=s, target="y_abn_5", role=role,
                             name=f"{ARCH_NAMES[arch]} | {SET_NAMES[s]}"))
    for arch in ARCH:
        plan.append(dict(id=f"original_{arch}", arch=arch, set="A", target="y_raw_5", role="reference",
                         name=f"Original {ARCH_NAMES[arch]} | raw-return target"))
    plan += [
        dict(id="method_a", arch="method_a", set="method_a", target="y_abn_5", role="reference",
             name="Method A | expanding OLS"),
        dict(id="rule", arch="rule", set="rule", target=None, role="reference", name="Rule strategy"),
        dict(id="base_rate", arch="base_rate", set="base_rate", target="y_abn_5", role="reference",
             name="Historical base rate"),
    ]
    return plan


PLAN = model_plan()
BY_ID = {m["id"]: m for m in PLAN}


def features_of(m):
    if m["set"] in SETS:
        return SETS[m["set"]]
    if m["set"] == "method_a":
        return list(regress.FEATURES)
    return []


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def utc(values):
    return pd.to_datetime(values, utc=True)


def dump(path, obj):
    with open(path, "x", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, default=str, ensure_ascii=False)
        f.write("\n")


def save(out, name, frame):
    path = out / f"{name}.csv"
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite {path}")
    pd.DataFrame(frame).to_csv(path, index=False)


def existing_files():
    result = {}
    for folder in ("eventkit", "data", "out", "cache", "reports", "extraction", "ingestion", "validation", "tests", "web"):
        for p in sorted((ROOT / folder).rglob("*")):
            if not p.is_file() or "__pycache__" in p.parts:
                continue
            if (DEFAULT_OUT in p.parents or p == DEFAULT_REPORT or p == Path(__file__).resolve()
                    or p == ROOT / "reports" / "controlled_model_comparison_writer.py"):
                continue
            result[str(p.relative_to(ROOT))] = sha(p)
    for name in ("run.py", "README.md"):
        result[name] = sha(ROOT / name)
    return result


# ---------- data ----------

def cached_documents(cik, accession):
    path = sec.CACHE / "filings" / f"{accession}.json.gz"
    if not path.exists():
        raise FileNotFoundError(f"Cached filing missing; this analysis does not download data: {path}")
    return sec.filing_documents(cik, accession)


def submission_index(universe):
    """Acceptance times from the saved SEC submission lists, read directly from disk."""
    index = {}
    for cik in universe.cik:
        path = sec.CACHE / f"sub_{str(int(cik)).zfill(10)}.json"
        if not path.exists():
            continue
        recent = json.loads(path.read_text())["filings"]["recent"]
        for i, acc in enumerate(recent["accessionNumber"]):
            index[acc] = timing.filing_times({
                "accepted_at": recent["acceptanceDateTime"][i],
                "filing_date": recent["filingDate"][i],
            })
    return index


def filing_features(events, universe):
    """Existing rule-based extraction from each event's primary cached filing, plus provenance."""
    subs = submission_index(universe)
    ordered = events.sort_values(["accepted_at", "event_id"], kind="stable")
    earlier_words, rows, audit = {}, [], []
    for ev in json.loads(ordered.to_json(orient="records", date_format="iso")):
        doc = cached_documents(ev["cik"], ev["accession"])
        docs = doc["documents"]
        text = "\n".join(d["html"] for d in docs)
        q = extract.rule_extract({"form": ev["form"], "items": ev["items"]}, text, set())
        rec = {"event_id": ev["event_id"]}
        if q is None:
            rec["proxy_tone"] = np.nan
            for k in TYPES:
                rec[f"proxy_type_{k}"] = np.nan
        else:
            rec["proxy_tone"] = {"positive": 1.0, "mixed": 0.0, "negative": -1.0}[q["tone"]]
            for k in TYPES:
                rec[f"proxy_type_{k}"] = float(k in q["also"])
        rows.append(rec)

        words = fundamentals.shingles(" ".join(extract.plain(d["html"]) for d in docs[1:] or docs))
        prior = earlier_words.setdefault(str(ev["cik"]), [])
        novelty = fundamentals.novelty(words, [w for _, w in prior])
        prior.append((ev["event_id"], words))
        fresh = fundamentals.extract(ev, docs, None)
        mismatches = []
        for f in B:
            if f in ("revenue_vs_own_guidance_pct", "full_year_guidance_change_pct", "guidance_sign"):
                continue
            a, b = ev.get(f), fresh.get(f)
            if not same_value(a, b):
                mismatches.append(f)
        header = doc.get("accepted_local")
        header_utc = pd.Timestamp(header).tz_localize(timing.SOURCE_TZ).tz_convert("UTC") if header else pd.NaT
        audit.append({
            "event_id": ev["event_id"], "accession": ev["accession"],
            "filing_cache_sha256": sha(sec.CACHE / "filings" / f"{ev['accession']}.json.gz"),
            "sec_header_utc": header_utc,
            "sec_public_at": ev["sec_public_at"],
            "available_basis": ev["available_basis"],
            "novelty_recomputed": novelty,
            "fundamental_mismatches": ",".join(mismatches),
            "prior_novelty_events": ",".join(i for i, _ in prior[:-1]),
            "linked_accessions": ",".join(ev["filing_accessions"]),
            "linked_latest_public_at": max(
                [pd.Timestamp(subs[a]["sec_public_at"]) for a in ev["filing_accessions"] if a in subs]
                or [pd.Timestamp(ev["sec_public_at"])]),
            "linked_missing_timestamps": sum(a not in subs for a in ev["filing_accessions"]),
        })
    return pd.DataFrame(rows), pd.DataFrame(audit)


def same_value(a, b):
    a_missing = a is None or (not isinstance(a, (list, dict)) and pd.isna(a))
    b_missing = b is None or (not isinstance(b, (list, dict)) and pd.isna(b))
    if a_missing or b_missing:
        return bool(a_missing and b_missing)
    return bool(np.isclose(float(a), float(b), rtol=1e-8, atol=1e-10))


def assemble(events, prices, universe, proxies):
    ready = diag.build(events, prices, universe)
    extra = [f for f in B if f not in ready.columns]
    add = events[["event_id"] + extra].copy()
    for f in extra:
        add[f] = pd.to_numeric(add[f])
    ready = ready.merge(add, on="event_id", how="left", validate="one_to_one")
    ready = ready.merge(proxies, on="event_id", how="left", validate="one_to_one")
    return ready.sort_values(["reaction_day", "ticker"]).reset_index(drop=True)


def evaluation_mask(ready):
    exits = ready.exit_day.to_numpy()
    return np.array([(exits < d).sum() >= strategies.WARMUP for d in ready.reaction_day.to_numpy()])


def input_hashes(events):
    names = ["out/events.json", "cache/prices.csv", "data/universe.csv",
             "reports/signal_diagnostic_predictions.csv", "out/compare.json"]
    names += [str(p.relative_to(ROOT)) for p in sorted((ROOT / "eventkit").glob("*.py"))]
    names += ["reports/signal_diagnostic_report.py", "reports/controlled_model_comparison_report.py",
             "reports/controlled_model_comparison_writer.py"]
    names += [f"cache/filings/{a}.json.gz" for a in sorted(set(events.accession))]
    names += [str(p.relative_to(ROOT)) for p in sorted((ROOT / "cache").glob("sub_*.json"))]
    return {n: sha(ROOT / n) for n in names}


def configuration():
    return {
        "target": {
            "column": "y_abn_5",
            "formula": "(Close_stock,exit / Open_stock,entry - 1) - (Close_SPY,exit / Open_SPY,entry - 1)",
            "decision": "Close of the reaction day",
            "entry": "Next trading day's open",
            "exit": "Close five trading sessions after the entry day",
            "positive": "AR > 0", "negative": "AR <= 0",
        },
        "training": {
            "rule": "All complete panel events with exit_day < current reaction_day",
            "minimum_events": strategies.WARMUP,
            "schedule": "Refit at every evaluated event; expanding window",
        },
        "architectures": {
            "ridge": {"role": "primary", "penalty": strategies.RIDGE_LAMBDA, "intercept_penalized": False,
                      "standardization": "Training mean and population standard deviation"},
            "bayes": {"role": "secondary", "prior_precision": "1 for slopes, 1e-6 for intercept",
                      "trade_probability": strategies.BAYES_PROB},
            "ml": {"role": "secondary", "class": "HistGradientBoostingRegressor", **ML_PARAMS},
            "method_a": {"role": "reference", "class": "OLS"},
        },
        "preprocessing": "Missing filing values are replaced by the observed mean of the current training events. "
                         "If a feature is entirely missing in training, it is set to 0 for training and prediction. "
                         "No clipping, no feature selection, no missingness indicators.",
        "probability": "Normal probability that the SPY-adjusted return is positive, centered on the forecast. "
                       "Ridge and ML use the standard deviation of training residuals; Bayes uses its predictive variance.",
        "trading": "Existing rules: ridge and ML trade when the absolute forecast exceeds round-trip cost; "
                   "Bayes trades when the probability of clearing cost is at least 0.60. "
                   "Method A uses the ridge rule. Existing simulator, sizing and costs.",
        "ranking": "Existing same-day construction: at least two events; k = max(1, floor(n/3)); "
                   "equal weights; 100% long and 100% short; fractional ties; skip days with identical scores.",
        "primary_metrics": METRICS,
        "primary_comparisons": [f"ridge_{a} minus ridge_{b}" for a, b in PRIMARY_PAIRS],
        "exploratory_comparisons": [f"{a} minus {b}" for a, b in EXTRA_PAIRS],
        "bootstrap": {
            "draws": DRAWS, "seed": SEED,
            "methods": ["company", "time_block", "quarter", "two_way_product", "two_way_inclusion_exclusion"],
            "main_method": "two_way_product, retained from the previous diagnostic",
            "time_block_days": 14,
            "paired": "Identical resamples for every model",
        },
        "multiple_comparisons": {
            "reported_primary_level": 0.99,
            "fully_corrected_level": FULL_LEVEL,
            "primary_tests": N_PRIMARY,
            "rule": "99% intervals are retained for continuity. A credible improvement also requires the "
                    "Bonferroni interval across all 12 primary tests (4 comparisons x 3 metrics) to exclude zero.",
        },
        "verdict_rule": "A primary ridge improvement is credible only if its fully corrected two-way interval is above zero, "
                        "the other bootstrap methods agree in sign, it remains positive after removing its two strongest "
                        "quarters, and it remains positive when any single company is removed. "
                        "Otherwise the result is inconclusive or shows no improvement.",
        "refit_sensitivity": {"draws": REFIT_DRAWS, "models": ["ridge_A", "ridge_B", "ridge_C", "ridge_D"],
                              "method": "Two-way weighted refits on past training events"},
        "excluded_data": ["data/extracted_filings", "data/audited_filings", "data/raw_filings",
                          "LLM extraction outputs", "events after 2026-09-30"],
        "models": [{**m, "features": features_of(m), "n_features": len(features_of(m))} for m in PLAN],
    }


def freeze(out):
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"{out} already exists and is not empty. Choose an empty --out directory.")
    universe, prices, events = diag.load()
    proxies, filing_audit = filing_features(events, universe)
    ready = assemble(events, prices, universe, proxies)
    mask = evaluation_mask(ready)
    ev = ready[mask]
    previous = pd.read_csv(ROOT / "reports" / "signal_diagnostic_predictions.csv")
    if list(ev.event_id) != list(previous.event_id):
        raise SystemExit("The eligible events differ from the previous 278-event sample.")
    if len(ev) != 278 or int((ev.y_abn_5 > 0).sum()) != 126:
        raise SystemExit("Unexpected sample size or label counts.")
    out.mkdir(parents=True, exist_ok=True)
    sample = ready[["event_id", "ticker", "available_at", "decision_at", "entry_at", "exit_at",
                    "y_abn_5", "y_raw_5", "round_trip_cost"]].copy()
    sample["evaluated"] = mask
    save(out, "frozen_sample", sample)
    save(out, "frozen_features", ready[["event_id", "ticker"] + list(dict.fromkeys(A + B + C))])
    save(out, "filing_provenance", filing_audit)
    dump(out / "existing_files_before.json", existing_files())
    manifest = {
        "frozen_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "Frozen before fitting any model in this analysis. The evaluation period was examined in earlier analyses.",
        "configuration": configuration(),
        "sample": {
            "events": len(ev), "positive": int((ev.y_abn_5 > 0).sum()),
            "negative": int((ev.y_abn_5 <= 0).sum()), "companies": int(ev.ticker.nunique()),
            "first_decision": str(ev.reaction_day.min().date()), "last_decision": str(ev.reaction_day.max().date()),
            "complete_panel_events": len(ready),
        },
        "inputs_sha256": input_hashes(events),
        "frozen_files_sha256": {n: sha(out / n) for n in
                                ("frozen_sample.csv", "frozen_features.csv", "filing_provenance.csv")},
        "environment": {"python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__,
                        "scipy": scipy.__version__, "scikit_learn": sklearn.__version__},
    }
    dump(out / "preregistration.json", manifest)
    (out / "preregistration.sha256").write_text(sha(out / "preregistration.json") + "\n")
    print(f"Froze configuration and sample in {out}")


# ---------- models ----------

def impute(train_x, row_x):
    with np.errstate(invalid="ignore"):
        count = np.isfinite(train_x).sum(axis=0)
        mean = np.where(count > 0, np.nansum(train_x, axis=0) / np.maximum(count, 1), 0.0)
    return (np.where(np.isfinite(train_x), train_x, mean),
            np.where(np.isfinite(row_x), row_x, mean))


def fit_predict(arch, train_x, y, row_x, cost):
    """Separate implementation of the existing architectures for an arbitrary feature list."""
    x, xr = impute(train_x, row_x)
    if arch == "ml":
        model = HistGradientBoostingRegressor(**ML_PARAMS)
        model.fit(x, y)
        pred = float(model.predict(xr.reshape(1, -1))[0])
        fitted = model.predict(x)
        sigma = float(np.std(y - fitted, ddof=1)) if len(y) > 2 else 0.05
        sd = max(sigma, 1e-4)
    else:
        mean, std = x.mean(axis=0), x.std(axis=0)
        std[std < 1e-8] = 1.0
        xs, z = (x - mean) / std, (xr - mean) / std
        design = np.column_stack([np.ones(len(xs)), xs])
        point = np.concatenate([[1.0], z])
        if arch == "ridge":
            penalty = np.eye(design.shape[1]) * strategies.RIDGE_LAMBDA
            penalty[0, 0] = 0.0
            beta = np.linalg.solve(design.T @ design + penalty, design.T @ y)
            pred = float(point @ beta)
            resid = y - design @ beta
            sigma = float(resid.std(ddof=1)) if len(resid) > 2 else 0.05
            sd = max(sigma, 1e-4)
        elif arch == "bayes":
            beta_ols, *_ = np.linalg.lstsq(design, y, rcond=None)
            resid = y - design @ beta_ols
            sigma2 = float(np.var(resid, ddof=1)) if len(resid) > 2 else 0.0025
            sigma2 = max(sigma2, 1e-6)
            prior = np.eye(design.shape[1])
            prior[0, 0] = 1e-6
            cov = np.linalg.pinv(design.T @ design / sigma2 + prior)
            beta = cov @ (design.T @ y / sigma2)
            pred = float(point @ beta)
            sd = math.sqrt(max(float(sigma2 + point @ cov @ point), 1e-8))
        else:
            raise ValueError(arch)
    prob = float(norm.cdf(pred / sd))
    if arch == "bayes":
        p_long = 1.0 - strategies._phi((cost - pred) / sd)
        p_short = strategies._phi((-cost - pred) / sd)
        side = 0
        if p_long >= strategies.BAYES_PROB and p_long >= p_short:
            side = 1
        elif p_short >= strategies.BAYES_PROB:
            side = -1
    else:
        side = strategies._side_from_forecast(pred, cost)
    return pred, prob, int(side)


def walk_forward(ready, plan=PLAN, limit=None, record=True):
    arrays = {m["id"]: ready[features_of(m)].to_numpy(float) for m in plan if features_of(m)}
    targets = {t: ready[t].to_numpy(float) for t in ("y_abn_5", "y_raw_5")}
    exits = ready.exit_day.to_numpy()
    predictions, training, sparsity, rule_calls = [], [], [], []
    cache = {}
    for i, row in enumerate(ready.itertuples(index=False)):
        past = np.flatnonzero(exits < np.datetime64(row.reaction_day))
        if len(past) < strategies.WARMUP:
            continue
        if limit is not None and row.reaction_day > limit:
            break
        train = ready.iloc[past]
        key = past.tobytes()
        for m in plan:
            mid, arch = m["id"], m["arch"]
            if arch == "rule":
                history = compare._rule_history_before(ready, row.reaction_day, rule_calls)
                side = int(strategies.rule_decision(row, history)["side"])
                rule_calls.append({"event_id": row.event_id, "side": side})
                pred, prob = float(side), np.nan
            elif arch == "base_rate":
                prob = float((targets["y_abn_5"][past] > 0).mean())
                pred = float(targets["y_abn_5"][past].mean())
                side = 0
            elif arch == "method_a":
                ck = ("method_a", key)
                if ck not in cache:
                    cache[ck] = regress.fit(train)
                fitted = cache[ck]
                x = np.array([1.0] + [getattr(row, f) for f in regress.FEATURES])
                pred = float(x @ fitted["beta"])
                prob = float(norm.cdf(pred / max(fitted["resid_std"], 1e-4)))
                side = int(strategies._side_from_forecast(pred, row.round_trip_cost))
            else:
                pred, prob, side = fit_predict(
                    arch, arrays[mid][past], targets[m["target"]][past], arrays[mid][i], row.round_trip_cost)
            predictions.append({"model": mid, "event_id": row.event_id, "forecast": pred,
                                "probability": prob, "side": int(side)})
        if record:
            tr_exit = utc(train.exit_at)
            training.append({
                "event_id": row.event_id, "decision_at": row.decision_at, "n_train": len(past),
                "n_train_same_company": int((train.ticker == row.ticker).sum()),
                "latest_train_exit_at": tr_exit.max().isoformat(),
                "unmatured_train_events": int((tr_exit >= pd.Timestamp(row.decision_at)).sum()),
                "train_events_overlapping_new_holding": int((tr_exit >= pd.Timestamp(row.entry_at)).sum()),
                "earlier_events_purged": int(((ready.reaction_day < row.reaction_day) &
                                              (ready.exit_day >= row.reaction_day)).sum()),
                "train_ids_sha256": hashlib.sha256(
                    "\n".join(train.event_id).encode()).hexdigest(),
            })
            for f in dict.fromkeys(A + B + C):
                v = ready[f].to_numpy(float)[past]
                obs = v[np.isfinite(v)]
                filled = np.where(np.isfinite(v), v, obs.mean() if len(obs) else 0.0)
                sparsity.append((f, len(obs) == 0, float(np.std(filled)) < 1e-8,
                                 not np.isfinite(ready.at[i, f])))
    return pd.DataFrame(predictions), pd.DataFrame(training), pd.DataFrame(
        sparsity, columns=["feature", "all_missing", "constant", "test_imputed"])


# ---------- simulation ----------

class Prices:
    def __init__(self, prices):
        self.open = prices.pivot(index="date", columns="ticker", values="open").sort_index()
        self.close = prices.pivot(index="date", columns="ticker", values="close").sort_index()
        self.calendar = list(sorted(prices.loc[prices.ticker == "SPY", "date"].unique()))


def simulate(calls, px, start, end):
    """Same accounting as eventkit.sim.simulate, with indexed prices and a common calendar."""
    orders = [d for d in calls if d["side"] != 0]
    for d in orders:
        if not pd.Timestamp(d["available_at"]) < pd.Timestamp(d["decision_at"]) < pd.Timestamp(d["entry_at"]):
            raise ValueError(f"{d['event_id']} would trade before its information was available")
    orders.sort(key=lambda d: (d["entry"], d["ticker"]))
    by_day = {}
    for d in orders:
        by_day.setdefault(d["entry"], []).append(d)
    cash, positions, trades, equity = float(sim.CAPITAL), [], [], []
    for day in [d for d in px.calendar if start <= d <= end]:
        for order in by_day.get(day, []):
            if any(p["ticker"] == order["ticker"] for p in positions):
                continue
            price = px.open.at[day, order["ticker"]]
            notional = order["notional"]
            if not np.isfinite(price) or price <= 0 or notional <= 0:
                continue
            if order["side"] > 0 and cash < notional * (1 + order["cost"]):
                continue
            if order["side"] < 0 and cash < notional:
                continue
            if order["side"] > 0:
                cash -= notional * (1 + order["cost"])
            else:
                cash += notional * (1 - order["cost"])
            positions.append({**order, "shares": notional / price, "entry_px": price})
        remaining = []
        for p in positions:
            if p["exit"] != day:
                remaining.append(p)
                continue
            price = px.close.at[day, p["ticker"]]
            if not np.isfinite(price) or price <= 0:
                remaining.append(p)
                continue
            if p["side"] > 0:
                proceeds = p["shares"] * price * (1 - p["cost"])
                cash += proceeds
                net = proceeds / (p["shares"] * p["entry_px"] * (1 + p["cost"])) - 1
            else:
                cover = p["shares"] * price * (1 + p["cost"])
                cash -= cover
                net = (p["shares"] * p["entry_px"] * (1 - p["cost"]) - cover) / (p["shares"] * p["entry_px"])
            trades.append({
                "event_id": p["event_id"], "ticker": p["ticker"], "side": p["side"],
                "entry": str(p["entry"].date()), "exit": str(p["exit"].date()),
                "notional": p["notional"], "capacity": p["capacity"], "net": float(net),
                "pnl": float(p["side"] * p["shares"] * (price - p["entry_px"])
                             - p["cost"] * p["shares"] * (price + p["entry_px"])),
                "prob": None,
            })
        positions = remaining
        long = short = 0.0
        marked = cash
        for p in positions:
            price = px.close.at[day, p["ticker"]]
            if not np.isfinite(price):
                continue
            value = p["shares"] * price
            marked += p["side"] * value
            if p["side"] > 0:
                long += value
            else:
                short += value
        equity.append({"date": day, "equity": float(marked), "long": float(long), "short": float(short)})
    return trades, pd.DataFrame(equity)


def make_calls(frame, sides):
    calls = []
    for row, side in zip(frame.itertuples(index=False), sides):
        calls.append({
            "event_id": row.event_id, "ticker": row.ticker, "side": int(side),
            "entry": row.entry, "exit": row.exit_day, "notional": float(row.capacity),
            "cost": float(row.one_way_cost), "available_at": row.available_at,
            "decision_at": row.decision_at, "entry_at": row.entry_at, "exit_at": row.exit_at,
            "prob": 0.5, "regime": "", "capacity": float(row.capacity),
        })
    return calls


# ---------- evaluation helpers ----------

def interval(values, level=0.95):
    v = np.asarray(values[1:], float)
    v = v[np.isfinite(v)]
    if len(v) == 0:
        return np.nan, np.nan
    tail = (1 - level) / 2 * 100
    lo, hi = np.percentile(v, [tail, 100 - tail])
    return float(lo), float(hi)


def safe_div(a, b):
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.asarray(a, float) / np.asarray(b, float)


class Evaluation:
    def __init__(self, frame, scores):
        self.frame = frame
        self.scores = scores
        self.y = frame.y_abn_5.to_numpy(float)
        self.up = self.y > 0
        self.cost = frame.round_trip_cost.to_numpy(float)
        self.day = diag.groups(frame, "day")

    def rank(self, w, mid, y=None):
        return diag.rank_corr(w, self.scores[mid]["forecast"], self.y if y is None else y, self.day)

    def spread(self, w, mid, net=True, key=None, y=None):
        return diag.spread(w, self.scores[mid]["forecast"], self.y if y is None else y,
                           self.day if key is None else key, self.cost if net else None)

    def auc(self, w, mid):
        return diag.auc(w, self.scores[mid]["forecast"], self.up)

    def active_days(self, mid):
        top, bottom = diag.legs(self.scores[mid]["forecast"], self.day)
        days = set(self.day[(top > 0) | (bottom > 0)].dropna())
        return days

    def common_key(self, a, b):
        common = self.active_days(a) & self.active_days(b)
        return self.day.where(self.day.isin(common))

    def metric(self, w, mid, name, key=None):
        if name == "roc_auc":
            return self.auc(w, mid)
        if name == "same_day_rank_corr":
            return self.rank(w, mid)
        if name == "same_day_net_spread":
            return self.spread(w, mid, True, key)
        p = self.scores[mid]["probability"]
        call = self.scores[mid]["call"]
        if name == "accuracy":
            return diag.wmean(w, (call == self.up).astype(float))
        if name == "balanced_accuracy":
            return diag.balanced(w, call, self.up)
        if name == "brier":
            return diag.wmean(w, (p - self.up) ** 2)
        raise ValueError(name)


def bootstrap_schemes(frame):
    rng_labels = {}
    block = (frame.reaction_day - frame.reaction_day.min()).dt.days // 14
    rng_labels["company"] = frame.ticker
    rng_labels["time_block"] = block
    rng_labels["quarter"] = frame.quarter
    schemes = {k: diag.one_way_weights(v, seed=SEED, draws=DRAWS) for k, v in rng_labels.items()}
    schemes["two_way_product"] = diag.draw_weights(frame, seed=SEED, draws=DRAWS)
    intersection = frame.ticker.astype(str) + "|" + block.astype(str)
    schemes["intersection"] = diag.one_way_weights(intersection, seed=SEED, draws=DRAWS)
    return schemes


def cg_interval(point, company, time, intersection, level):
    """Cameron-Gelbach-Miller combination of bootstrap variances."""
    vc, vt, vi = [float(np.nanvar(v[1:], ddof=1)) for v in (company, time, intersection)]
    raw = vc + vt - vi
    # A negative or undersized estimate is replaced by the largest one-way variance.
    var = max(raw, vc, vt, 0.0)
    z = float(norm.ppf(1 - (1 - level) / 2))
    return point - z * math.sqrt(var), point + z * math.sqrt(var), raw


def comparisons():
    out = []
    for arch in ARCH:
        for a, b in PRIMARY_PAIRS:
            out.append((f"{arch}_{a}", f"{arch}_{b}", "primary" if arch == "ridge" else "secondary"))
        for a, b in EXTRA_PAIRS:
            if f"{arch}_{a}" in BY_ID and f"{arch}_{b}" in BY_ID:
                out.append((f"{arch}_{a}", f"{arch}_{b}", "exploratory"))
        out.append((f"{arch}_A", f"original_{arch}", "target correction"))
    for ref in ("method_a", "rule"):
        out.append((ref, "ridge_A", "reference"))
    return out


def subset_metric(ev, idx, mid, name, key=None):
    idx = np.asarray(idx)
    w = np.ones((1, len(idx)))
    s = ev.scores[mid]["forecast"][idx]
    if name == "roc_auc":
        up = ev.up[idx]
        if up.all() or not up.any():
            return np.nan
        return float(diag.auc(w, s, up)[0])
    k = (ev.day if key is None else key).iloc[idx].reset_index(drop=True)
    if not k.notna().any():
        return np.nan
    if name == "same_day_rank_corr":
        return float(diag.rank_corr(w, s, ev.y[idx], k)[0])
    return float(diag.spread(w, s, ev.y[idx], k, ev.cost[idx])[0])


def daily_factors(px, universe):
    close = px.close
    rets = close.pct_change(fill_method=None)
    stocks = [t for t in universe.ticker if t in rets.columns]
    market_ret = rets["SPY"]
    peer = rets[stocks].mean(axis=1)
    return pd.DataFrame({"spy": market_ret, "sector_minus_spy": peer - market_ret})


def trading_summary(trades, equity, factors, frame):
    values = equity.equity.to_numpy(float)
    metrics = sim.metrics(equity[["date", "equity"]], trades)
    rets = pd.Series(values, index=pd.DatetimeIndex(equity.date)).pct_change()
    rets.iloc[0] = values[0] / sim.CAPITAL - 1
    f = factors.reindex(rets.index).fillna(0.0)
    x = np.column_stack([np.ones(len(f)), f.spy, f.sector_minus_spy])
    beta = np.linalg.lstsq(x, rets.to_numpy(), rcond=None)[0]
    one = np.linalg.lstsq(x[:, :2], rets.to_numpy(), rcond=None)[0]
    net = np.array([t["net"] for t in trades], float)
    lookup = frame.set_index("event_id")
    adj = [t["side"] * lookup.at[t["event_id"], "y_abn_5"] - lookup.at[t["event_id"], "round_trip_cost"] for t in trades]
    sector = [t["side"] * lookup.at[t["event_id"], "y_sector_5"] - lookup.at[t["event_id"], "round_trip_cost"] for t in trades]
    eq = equity.equity.replace(0, np.nan)
    return {
        "trades": len(trades),
        "long_trades": int(sum(t["side"] > 0 for t in trades)),
        "short_trades": int(sum(t["side"] < 0 for t in trades)),
        "mean_trade_net": float(net.mean()) if len(net) else np.nan,
        "median_trade_net": float(np.median(net)) if len(net) else np.nan,
        "mean_trade_spy_adjusted_net": float(np.mean(adj)) if adj else np.nan,
        "mean_trade_sector_adjusted_net": float(np.mean(sector)) if sector else np.nan,
        "cumulative_return": metrics["net_return"],
        "sharpe": metrics["sharpe"] if metrics["sharpe"] is not None else np.nan,
        "max_drawdown": metrics["max_drawdown"],
        "turnover": metrics["turnover"],
        "annualized_turnover": metrics["turnover"] * 252 / len(equity),
        "spy_beta": float(one[1]),
        "spy_beta_with_sector": float(beta[1]),
        "sector_beta": float(beta[2]),
        "annualized_alpha": float(beta[0] * 252),
        "average_net_exposure": float(((equity.long - equity.short) / eq).mean()),
        "average_gross_exposure": float(((equity.long + equity.short) / eq).mean()),
    }


# ---------- leakage audit ----------

def audit_timing(ready, frame, events, prices, filing_audit, training):
    checks = []

    def add(name, violations, checked, detail):
        checks.append({"check": name, "violations": int(violations), "checked": int(checked),
                       "status": "pass" if int(violations) == 0 else "fail", "detail": detail})

    f = frame.merge(filing_audit, on="event_id", how="left", validate="one_to_one")
    decision = utc(f.decision_at)
    add("Primary filing public before decision", (utc(f.sec_public_at) >= decision).sum(), len(f),
        "SEC public time must precede the decision close.")
    add("Pipeline availability before decision", (utc(f.available_at) >= decision).sum(), len(f),
        "Historical availability is the SEC public time plus an assumed 15 minutes.")
    add("SEC header agrees with recorded acceptance", (utc(f.sec_header_utc) != utc(f.accepted_at)).sum(), len(f),
        "Acceptance timestamp inside each cached SEC submission.")
    add("Decision before entry and entry before exit",
        ((decision >= utc(f.entry_at)) | (utc(f.entry_at) >= utc(f.exit_at))).sum(), len(f),
        "Decision close, next open, scheduled exit close.")
    add("Training outcomes matured before decision", training.unmatured_train_events.sum(),
        training.n_train.sum(), "Counts event-by-training-observation pairs.")
    add("Training windows overlap the predicted holding window",
        training.train_events_overlapping_new_holding.sum(), training.n_train.sum(),
        "Training exits must precede the new entry.")

    px = Prices(prices)
    cal = pd.DatetimeIndex(px.calendar)
    bad_window = bad_target = 0
    for r in ready.itertuples():
        d, e, x = cal.get_loc(r.reaction_day), cal.get_loc(r.entry), cal.get_loc(r.exit_day)
        bad_window += int(e != d + 1 or x != e + 5)
        stock = px.close.at[r.exit_day, r.ticker] / px.open.at[r.entry, r.ticker] - 1
        spy = px.close.at[r.exit_day, "SPY"] / px.open.at[r.entry, "SPY"] - 1
        bad_target += int(not (np.isclose(stock - spy, r.y_abn_5, atol=1e-12)
                               and np.isclose(stock, r.y_raw_5, atol=1e-12)))
    add("Entry and exit sessions", bad_window, len(ready), "Checked against the SPY trading calendar.")
    add("Raw and adjusted target reconstruction", bad_target, len(ready),
        "Both targets recomputed directly from cached prices.")

    add("Saved fundamentals match cached primary filings",
        (filing_audit.fundamental_mismatches.fillna("") != "").sum(), len(filing_audit),
        "Re-extracted with the existing fundamental extractor.")
    ev = events.set_index("event_id")
    fa = filing_audit.set_index("event_id")
    nov_bad = sum(not same_value(ev.at[i, "event_novelty"], fa.at[i, "novelty_recomputed"]) for i in fa.index)
    add("Novelty uses earlier releases only", nov_bad, len(fa),
        "Recomputed in acceptance order from the same issuer's earlier releases.")

    # Historical comparisons: revenue against own guidance and full-year guidance changes.
    ordered = events.sort_values(["accepted_at", "event_id"], kind="stable")
    rows = json.loads(ordered.to_json(orient="records", date_format="iso"))
    for r in rows:
        r["period_end"] = pd.Timestamp(r["period_end"]) if r.get("period_end") else None
    fundamentals.add_history(rows)
    hist_bad = 0
    for r in rows:
        for field in ("revenue_vs_own_guidance_pct", "full_year_guidance_change_pct"):
            hist_bad += int(not same_value(ev.at[r["event_id"], field], r[field]))
    add("Historical company guidance comparisons", hist_bad, 2 * len(rows),
        "Recomputed from earlier releases of the same issuer.")

    prior_bad = 0
    by_id = events.set_index("event_id")
    for r in f.itertuples():
        for i in filter(None, str(r.prior_novelty_events).split(",")):
            if i == "nan":
                continue
            if pd.Timestamp(by_id.at[i, "available_at"]) >= pd.Timestamp(r.decision_at):
                prior_bad += 1
    add("Earlier company releases available before decision", prior_bad, len(f),
        "Every earlier release used for novelty.")

    linked_late = (utc(f.linked_latest_public_at) >= decision)
    add("Linked filings public before decision", linked_late.sum(), len(f),
        "Later linked filings can affect event identity metadata; model inputs come from the primary filing.")
    return pd.DataFrame(checks), f


def lookahead_test(events, prices, universe, proxies, ready, predictions):
    """Scramble future prices and future filing features; earlier forecasts must stay fixed."""
    rng = np.random.default_rng(SEED)
    evaluated = ready[evaluation_mask(ready)]
    days = sorted(evaluated.reaction_day.unique())
    plan = [BY_ID[f"{a}_{s}"] for a in ARCH for s in ("A", "D")]
    rows = []
    for share in (0.25, 0.6):
        cut = pd.Timestamp(days[int(share * len(days))])
        fake_prices = prices.copy()
        later = fake_prices.date > cut
        for field in ("open", "close", "volume"):
            fake_prices.loc[later, field] = fake_prices.loc[later, field] * rng.uniform(0.5, 2.0, later.sum())
        fake_events = events.copy()
        future_ids = set(events.loc[events.reaction_session > cut, "event_id"])
        fake_proxies = proxies.copy()
        for field in B:
            if field in fake_events:
                m = fake_events.event_id.isin(future_ids)
                fake_events.loc[m, field] = pd.to_numeric(fake_events.loc[m, field]) * 3 + 1
        m = fake_proxies.event_id.isin(future_ids)
        for field in C[1:]:
            fake_proxies.loc[m, field] = 1 - fake_proxies.loc[m, field]
        m2 = fake_events.event_id.isin(future_ids)
        fake_events.loc[m2, "event_novelty"] = 0.123

        rebuilt = assemble(fake_events, fake_prices, universe, fake_proxies)
        # Future price changes can remove later rows whose outcomes are no longer valid.
        # Restore the original row set and replace only outcomes that had not matured by the cutoff.
        base = ready.copy()
        cols = list(dict.fromkeys(A + B + C))
        rb = rebuilt.set_index("event_id")
        early = base.reaction_day <= cut
        ids = base.loc[early, "event_id"]
        feature_diff = np.nanmax(np.abs(
            np.nan_to_num(rb.loc[ids, cols].to_numpy(float), nan=0) -
            np.nan_to_num(base.loc[early, cols].to_numpy(float), nan=0)))
        missing_diff = int((np.isnan(rb.loc[ids, cols].to_numpy(float)) !=
                            np.isnan(base.loc[early, cols].to_numpy(float))).sum())
        base.loc[early, cols] = rb.loc[ids, cols].to_numpy()
        immature = base.exit_day > cut
        for t in ("y_abn_5", "y_raw_5"):
            base.loc[immature, t] = rng.normal(0, 0.2, immature.sum())
        redo, _, _ = walk_forward(base, plan=plan, limit=cut, record=False)
        real = predictions.merge(redo[["model", "event_id"]], on=["model", "event_id"])
        merged = real.merge(redo, on=["model", "event_id"], suffixes=("_real", "_redo"))
        diff = float(np.max(np.abs(merged.forecast_real - merged.forecast_redo)))
        rows.append({
            "cutoff": str(cut.date()), "forecasts_checked": len(merged),
            "max_feature_difference": float(feature_diff), "missingness_differences": missing_diff,
            "max_forecast_difference": diff,
            "passed": bool(feature_diff < 1e-10 and missing_diff == 0 and diff < 1e-10),
        })
    return pd.DataFrame(rows)


# ---------- refit sensitivity ----------

def weighted_ridge(x, y, w, xr):
    keep = w > 0
    x, y, w = x[keep], y[keep], w[keep].astype(float)
    observed = np.isfinite(x)
    mass = (observed * w[:, None]).sum(axis=0)
    fill = np.where(mass > 0, (np.where(observed, x, 0) * w[:, None]).sum(axis=0) / np.maximum(mass, 1e-12), 0)
    x = np.where(observed, x, fill)
    xr = np.where(np.isfinite(xr), xr, fill)
    mean = (w[:, None] * x).sum(axis=0) / w.sum()
    std = np.sqrt((w[:, None] * (x - mean) ** 2).sum(axis=0) / w.sum())
    std[std < 1e-8] = 1
    design = np.column_stack([np.ones(len(x)), (x - mean) / std])
    point = np.concatenate([[1.0], (xr - mean) / std])
    penalty = np.eye(design.shape[1]) * strategies.RIDGE_LAMBDA
    penalty[0, 0] = 0
    dw = design * w[:, None]
    beta = np.linalg.solve(design.T @ dw + penalty, dw.T @ y)
    return float(point @ beta)


def refit_sensitivity(ready, frame, ev):
    """Refit primary ridge models under resampled histories.

    Warm-up events receive weights from the same company draw. Their time blocks precede
    the evaluation period, so each earlier block is drawn independently.
    """
    rng = np.random.default_rng(SEED + 1)
    companies = sorted(set(ready.ticker))
    cidx = {c: i for i, c in enumerate(companies)}
    start = frame.reaction_day.min()
    blocks = ((ready.reaction_day - start).dt.days // 14).to_numpy()
    eval_blocks = sorted(set(((frame.reaction_day - start).dt.days // 14).tolist()))
    warm_blocks = sorted(set(blocks[blocks < 0].tolist()))
    exits = ready.exit_day.to_numpy()
    positions = {e: i for i, e in enumerate(ready.event_id)}
    eval_pos = np.array([positions[e] for e in frame.event_id])
    pasts = [np.flatnonzero(exits < np.datetime64(d)) for d in frame.reaction_day]
    models = [f"ridge_{s}" for s in ("A", "B", "C", "D")]
    arrays = {m: ready[features_of(BY_ID[m])].to_numpy(float) for m in models}
    y = ready.y_abn_5.to_numpy(float)
    comp = ready.ticker.map(cidx).to_numpy()

    # Equivalence with the unweighted fit.
    worst = 0.0
    for m in models:
        p = weighted_ridge(arrays[m][pasts[0]], y[pasts[0]], np.ones(len(pasts[0])), arrays[m][eval_pos[0]])
        worst = max(worst, abs(p - ev.scores[m]["forecast"][0]))

    records = []
    for draw in range(REFIT_DRAWS):
        cc = rng.multinomial(len(companies), np.full(len(companies), 1 / len(companies)))
        weights_block = {}
        for group in (eval_blocks, warm_blocks):
            if group:
                counts = rng.multinomial(len(group), np.full(len(group), 1 / len(group)))
                weights_block.update(dict(zip(group, counts)))
        w_all = cc[comp] * np.array([weights_block[b] for b in blocks])
        w_eval = w_all[eval_pos].astype(float)[None, :]
        scores = {}
        for m in models:
            pred = np.empty(len(frame))
            for j, past in enumerate(pasts):
                if w_all[past].sum() < 2:
                    pred[j] = np.nan
                else:
                    pred[j] = weighted_ridge(arrays[m][past], y[past], w_all[past], arrays[m][eval_pos[j]])
            scores[m] = pred
        one = np.ones((1, len(frame)))
        values = {}
        for m in models:
            for mode, w in (("training_only", one), ("training_and_evaluation", w_eval)):
                s = scores[m]
                if not np.isfinite(s).all():
                    continue
                with np.errstate(invalid="ignore", divide="ignore"):
                    vals = {
                        "roc_auc": diag.auc(w, s, ev.up)[0] if w[0, ev.up].sum() and w[0, ~ev.up].sum() else np.nan,
                        "same_day_rank_corr": diag.rank_corr(w, s, ev.y, ev.day)[0],
                        "same_day_net_spread": diag.spread(w, s, ev.y, ev.day, ev.cost)[0],
                    }
                for metric, value in vals.items():
                    values[mode, m, metric] = value
        for mode in ("training_only", "training_and_evaluation"):
            for a, b in PRIMARY_PAIRS:
                for metric in METRICS:
                    va = values.get((mode, f"ridge_{a}", metric), np.nan)
                    vb = values.get((mode, f"ridge_{b}", metric), np.nan)
                    records.append({"draw": draw, "mode": mode, "comparison": f"{a} minus {b}",
                                    "metric": metric, "difference": va - vb})
    return pd.DataFrame(records), worst


# ---------- main analysis ----------

def feature_tables(ready, frame, sparsity):
    detail, summary = [], []
    sp = sparsity.groupby("feature").agg(
        fits=("constant", "size"), constant_fits=("constant", "sum"),
        all_missing_fits=("all_missing", "sum"), evaluation_values_imputed=("test_imputed", "sum"))
    for m in PLAN:
        fs = features_of(m)
        if not fs:
            continue
        x = frame[fs]
        sparse, constant = [], []
        for f in fs:
            obs = x[f].dropna()
            is_sparse = bool(x[f].isna().mean() > 0.5)
            is_constant = bool(obs.nunique() <= 1)
            if is_sparse:
                sparse.append(f)
            if is_constant:
                constant.append(f)
            detail.append({
                "model": m["id"], "feature": f,
                "evaluation_events": len(frame),
                "evaluation_observed": int(x[f].notna().sum()),
                "evaluation_missing": int(x[f].isna().sum()),
                "evaluation_missing_share": float(x[f].isna().mean()),
                "full_panel_missing_share": float(ready[f].isna().mean()),
                "unique_observed_values": int(obs.nunique()),
                "sparse_over_50pct_missing": is_sparse, "constant_in_evaluation": is_constant,
                **({k: int(v) for k, v in sp.loc[f].items()} if f in sp.index else {}),
            })
        summary.append({
            "model": m["id"], "name": m["name"], "features": len(fs),
            "evaluation_events": len(frame),
            "events_all_features_observed": int(x.notna().all(axis=1).sum()),
            "events_any_feature_observed": int(x.notna().any(axis=1).sum()),
            "events_predicted_after_imputation": len(frame),
            "missing_cell_share": float(x.isna().to_numpy().mean()),
            "sparse_features": ", ".join(sparse),
            "constant_features": ", ".join(constant),
        })
    return pd.DataFrame(summary), pd.DataFrame(detail)


def verify_original(ready, frame, scores):
    """Check the separate implementation against existing functions and saved forecasts."""
    previous = pd.read_csv(ROOT / "reports" / "signal_diagnostic_predictions.csv").set_index("event_id")
    rows = []
    mapping = {
        "original_ridge": "f_regression", "original_bayes": "f_bayes", "original_ml": "f_ml",
        "ridge_A": "f_regression_abn", "bayes_A": "f_bayes_abn", "ml_A": "f_ml_abn",
        "method_a": "f_method_a", "rule": "f_rule",
    }
    for mid, col in mapping.items():
        diff = float(np.max(np.abs(scores[mid]["forecast"] - previous.loc[frame.event_id, col].to_numpy(float))))
        rows.append({"check": f"{mid} versus previous diagnostic {col}", "max_difference": diff,
                     "passed": diff < 1e-9})

    funcs = {"ridge": strategies.ridge_decision, "bayes": strategies.bayes_decision, "ml": strategies.ml_decision}
    side_bad = 0
    prob_note = 0
    for j in np.linspace(0, len(frame) - 1, 12).astype(int):
        row = next(frame.iloc[j:j + 1].itertuples(index=False))
        train = ready[ready.exit_day < row.reaction_day]
        for arch, fn in funcs.items():
            for mid, target in ((f"original_{arch}", "y_raw_5"), (f"ridge_{arch}", "y_abn_5")):
                mid = f"original_{arch}" if target == "y_raw_5" else f"{arch}_A"
                call = fn(row, train.assign(y_raw_5=train[target]))
                side_bad += int(call["side"] != scores[mid]["side"][j])
    rows.append({"check": "Trading sides versus existing strategy functions (12 events)",
                 "max_difference": float(side_bad), "passed": side_bad == 0})
    return rows


def concentration(ev, pairs):
    frame = ev.frame
    rows, details = [], []
    week = frame.reaction_day.dt.strftime("%G-W%V")
    all_idx = np.arange(len(frame))
    for a, b, role in pairs:
        key = ev.common_key(a, b)
        for metric in METRICS:
            def diff(idx):
                return subset_metric(ev, idx, a, metric, key) - subset_metric(ev, idx, b, metric, key)

            full = diff(all_idx)
            rec = {"model": a, "baseline": b, "role": role, "metric": metric, "full_difference": full}
            for label, groups in (("company", frame.ticker), ("quarter", frame.quarter), ("week", week)):
                vals = {}
                for g in sorted(groups.unique()):
                    idx = np.flatnonzero((groups != g).to_numpy())
                    vals[g] = diff(idx)
                    details.append({"model": a, "baseline": b, "metric": metric,
                                    "excluded_type": label, "excluded": g, "difference": vals[g]})
                finite = {g: v for g, v in vals.items() if np.isfinite(v)}
                lo = min(finite, key=finite.get)
                hi = max(finite, key=finite.get)
                rec.update({
                    f"leave_one_{label}_out_min": finite[lo], f"leave_one_{label}_out_min_excluded": lo,
                    f"leave_one_{label}_out_max": finite[hi], f"leave_one_{label}_out_max_excluded": hi,
                })
                if label in ("quarter", "week"):
                    # The strongest periods are those whose removal lowers the difference most.
                    best = sorted(finite, key=finite.get)[:2]
                    idx = np.flatnonzero(~groups.isin(best).to_numpy())
                    rec[f"without_two_strongest_{label}s"] = diff(idx)
                    rec[f"two_strongest_{label}s"] = ", ".join(map(str, best))
            rows.append(rec)
    return pd.DataFrame(rows), pd.DataFrame(details)


def run(out, report):
    manifest_path = out / "preregistration.json"
    if not manifest_path.exists():
        raise SystemExit("Run `freeze` first.")
    if (out / "preregistration.sha256").read_text().strip() != sha(manifest_path):
        raise SystemExit("The frozen preregistration was changed.")
    manifest = json.loads(manifest_path.read_text())
    universe, prices, events = diag.load()
    if manifest["inputs_sha256"] != input_hashes(events):
        raise SystemExit("Inputs or analysis code changed after freezing. Freeze a new run in an empty directory.")
    for n, h in manifest["frozen_files_sha256"].items():
        if sha(out / n) != h:
            raise SystemExit(f"Frozen file changed: {n}")
    if report.exists() or (out / "run_started.json").exists():
        raise SystemExit("This analysis has already started or produced a report. Use an empty --out directory.")
    dump(out / "run_started.json", {"started_at_utc": datetime.now(timezone.utc).isoformat(),
                                   "preregistration_sha256": sha(manifest_path)})

    frozen = pd.read_csv(out / "frozen_features.csv")
    proxies = frozen[["event_id"] + C[1:]]
    ready = assemble(events, prices, universe, proxies)
    print("Fitting walk-forward models", flush=True)
    predictions, training, sparsity = walk_forward(ready)
    frame = ready[evaluation_mask(ready)].reset_index(drop=True)
    frame["quarter"] = frame.reaction_day.dt.to_period("Q").astype(str)
    frame["y_sector_5"] = frame.y_raw_5 - diag.sector_returns(frame, prices, universe)

    scores = {}
    for m in PLAN:
        p = predictions[predictions.model == m["id"]].set_index("event_id").loc[frame.event_id]
        forecast = p.forecast.to_numpy(float)
        prob = p.probability.to_numpy(float)
        if m["arch"] == "rule":
            base = scores["base_rate"]["probability"] if "base_rate" in scores else None
            call = forecast > 0
        elif m["arch"] == "base_rate":
            call = prob >= 0.5
        else:
            call = forecast > 0
        # The base-rate classifier is scored by its historical probability, as in the previous diagnostic.
        if m["arch"] == "base_rate":
            forecast = prob.copy()
        scores[m["id"]] = {"forecast": forecast, "probability": prob,
                           "side": p.side.to_numpy(int), "call": np.asarray(call, bool)}
    base_call = scores["base_rate"]["call"]
    rule = scores["rule"]["forecast"]
    scores["rule"]["call"] = np.where(rule == 0, base_call, rule > 0).astype(bool)

    ev = Evaluation(frame, scores)
    print("Verifying existing models", flush=True)
    verification = verify_original(ready, frame, scores)

    fsummary, fdetail = feature_tables(ready, frame, sparsity)
    save(out, "feature_summary", fsummary)
    save(out, "feature_details", fdetail)

    print("Bootstrapping", flush=True)
    schemes = bootstrap_schemes(frame)
    main_w = schemes["two_way_product"]
    one = np.ones((1, len(frame)))
    directional, ranking, calibration = [], [], []
    rankable = [m["id"] for m in PLAN if m["arch"] != "base_rate"]

    for m in PLAN:
        mid = m["id"]
        s = scores[mid]
        rec = {"model": mid, "name": m["name"], "role": m["role"], "events": len(frame)}
        for metric in ("roc_auc", "accuracy", "balanced_accuracy", "brier"):
            if metric == "brier" and not np.isfinite(s["probability"]).all():
                rec.update({metric: np.nan, f"{metric}_ci95_low": np.nan, f"{metric}_ci95_high": np.nan})
                continue
            if mid == "base_rate" and metric == "roc_auc":
                pass
            vals = ev.metric(main_w, mid, metric)
            lo, hi = interval(vals)
            rec.update({metric: float(vals[0]), f"{metric}_ci95_low": lo, f"{metric}_ci95_high": hi})
        rec["predicted_positive_share"] = float(s["call"].mean())
        directional.append(rec)

        if np.isfinite(s["probability"]).all():
            p = s["probability"]
            bins = pd.qcut(pd.Series(p).rank(method="first"), 3, labels=["low", "middle", "high"])
            for b in ("low", "middle", "high"):
                mask = (bins == b).to_numpy()
                calibration.append({"model": mid, "bin": b, "events": int(mask.sum()),
                                    "mean_predicted_probability": float(p[mask].mean()),
                                    "observed_positive_share": float(ev.up[mask].mean())})

        if mid in rankable:
            active = ev.active_days(mid)
            active_mask = ev.day.isin(active)
            top, bottom = diag.legs(s["forecast"], ev.day)
            r = ev.rank(main_w, mid)
            gross = ev.spread(main_w, mid, False)
            net = ev.spread(main_w, mid, True)
            ranking.append({
                "model": mid, "name": m["name"], "role": m["role"],
                "eligible_days": int(ev.day.nunique()), "eligible_events": int(ev.day.notna().sum()),
                "portfolio_days": len(active), "portfolio_events": int(active_mask.sum()),
                "days_skipped_all_tied": int(ev.day.nunique() - len(active)),
                "rank_corr": float(r[0]), "rank_corr_ci95_low": interval(r)[0], "rank_corr_ci95_high": interval(r)[1],
                "long_gross": float((top * ev.y).sum() / top.sum()) if top.sum() else np.nan,
                "short_leg_gross": float((bottom * ev.y).sum() / bottom.sum()) if bottom.sum() else np.nan,
                "gross_spread": float(gross[0]),
                "gross_spread_ci95_low": interval(gross)[0], "gross_spread_ci95_high": interval(gross)[1],
                "net_spread": float(net[0]),
                "net_spread_ci95_low": interval(net)[0], "net_spread_ci95_high": interval(net)[1],
            })
    directional, ranking, calibration = map(pd.DataFrame, (directional, ranking, calibration))
    save(out, "directional_metrics", directional)
    save(out, "ranking_metrics", ranking)
    save(out, "calibration", calibration)

    pairs = comparisons()
    paired = []
    cache = {}

    def get(mid, metric, scheme, key=None, key_id=None):
        ck = (mid, metric, scheme, key_id)
        if ck not in cache:
            cache[ck] = ev.metric(schemes[scheme], mid, metric, key)
        return cache[ck]

    for a, b, role in pairs:
        key = ev.common_key(a, b)
        same = ev.active_days(a) == ev.active_days(b)
        for metric in METRICS + (["accuracy", "balanced_accuracy", "brier"] if role in ("primary", "secondary") else []):
            if metric in ("brier",) and (a == "rule" or b == "rule"):
                continue
            use_key = key if metric == "same_day_net_spread" and not same else None
            key_id = (a, b) if use_key is not None else None
            dist = {sc: get(a, metric, sc, use_key, key_id) - get(b, metric, sc, use_key, key_id)
                    for sc in schemes}
            point = float(dist["two_way_product"][0])
            for sc in ("company", "time_block", "quarter", "two_way_product"):
                v = dist[sc]
                lo95, hi95 = interval(v, .95)
                lo99, hi99 = interval(v, .99)
                lof, hif = interval(v, FULL_LEVEL)
                paired.append({
                    "model": a, "baseline": b, "role": role, "metric": metric, "method": sc,
                    "difference": point, "ci95_low": lo95, "ci95_high": hi95,
                    "ci99_low": lo99, "ci99_high": hi99,
                    "ci_full_bonferroni_low": lof, "ci_full_bonferroni_high": hif,
                    "bootstrap_mean": float(np.nanmean(v[1:])), "bootstrap_se": float(np.nanstd(v[1:], ddof=1)),
                    "valid_draws": int(np.isfinite(v[1:]).sum()),
                    "common_portfolio_days": int(key.nunique()) if metric == "same_day_net_spread" else np.nan,
                })
            args = (point, dist["company"], dist["time_block"], dist["intersection"])
            c95, c99, cf = [cg_interval(*args, level=l) for l in (.95, .99, FULL_LEVEL)]
            paired.append({
                "model": a, "baseline": b, "role": role, "metric": metric,
                "method": "two_way_inclusion_exclusion", "difference": point,
                "ci95_low": c95[0], "ci95_high": c95[1], "ci99_low": c99[0], "ci99_high": c99[1],
                "ci_full_bonferroni_low": cf[0], "ci_full_bonferroni_high": cf[1],
                "bootstrap_mean": np.nan, "bootstrap_se": math.sqrt(max(c95[2], 0)) if c95[2] >= 0 else np.nan,
                "valid_draws": DRAWS,
                "common_portfolio_days": int(key.nunique()) if metric == "same_day_net_spread" else np.nan,
            })
    paired = pd.DataFrame(paired)
    save(out, "paired_comparisons", paired)

    # Absolute intervals for every model under every resampling method.
    absolute = []
    for m in PLAN:
        mid = m["id"]
        for metric in METRICS:
            if mid == "base_rate" and metric != "roc_auc":
                continue
            dist = {sc: ev.metric(w, mid, metric) for sc, w in schemes.items()}
            point = float(dist["two_way_product"][0])
            for sc in ("company", "time_block", "quarter", "two_way_product"):
                v = dist[sc]
                lo, hi = interval(v)
                l99, h99 = interval(v, .99)
                absolute.append({"model": mid, "metric": metric, "method": sc, "value": point,
                                 "ci95_low": lo, "ci95_high": hi, "ci99_low": l99, "ci99_high": h99,
                                 "bootstrap_mean": float(np.nanmean(v[1:])),
                                 "bootstrap_se": float(np.nanstd(v[1:], ddof=1))})
            c95 = cg_interval(point, dist["company"], dist["time_block"], dist["intersection"], .95)
            c99 = cg_interval(point, dist["company"], dist["time_block"], dist["intersection"], .99)
            absolute.append({"model": mid, "metric": metric, "method": "two_way_inclusion_exclusion",
                             "value": point, "ci95_low": c95[0], "ci95_high": c95[1],
                             "ci99_low": c99[0], "ci99_high": c99[1],
                             "bootstrap_mean": np.nan, "bootstrap_se": (c95[1] - c95[0]) / (2 * norm.ppf(.975))})
    absolute = pd.DataFrame(absolute)
    save(out, "bootstrap_sensitivity", absolute)

    boot_diag = []
    day = ev.day
    keep, codes, dummies = diag._dummies(day)
    top, bottom = diag.legs(scores["ridge_A"]["forecast"], day)
    for sc, w0 in schemes.items():
        w = w0[1:]
        total = w.sum(axis=1)
        ess = safe_div(total ** 2, (w ** 2).sum(axis=1))
        wk = w[:, keep]
        lost = (((wk * top[keep]) @ dummies) == 0) | (((wk * bottom[keep]) @ dummies) == 0)
        boot_diag.append({
            "method": sc, "mean_total_weight": float(total.mean()),
            "zero_weight_share": float((w == 0).mean()),
            "maximum_event_weight": float(w.max()),
            "mean_effective_events": float(np.mean(ess)),
            "mean_same_day_groups_lost": float(lost.sum(axis=1).mean()),
            "same_day_groups": int(day.nunique()),
        })
    boot_diag = pd.DataFrame(boot_diag)
    save(out, "bootstrap_diagnostics", boot_diag)

    print("Simulating trades", flush=True)
    px = Prices(prices)
    start, end = frame.entry.min(), frame.exit_day.max()
    factors = daily_factors(px, universe)
    trading, all_trades, all_equity = [], [], []
    for m in PLAN:
        mid = m["id"]
        variants = [("existing_rule", scores[mid]["side"])]
        if m["arch"] not in ("rule", "base_rate"):
            variants.append(("sign_every_event", np.where(scores[mid]["forecast"] > 0, 1, -1)))
        for variant, sides in variants:
            calls = make_calls(frame, sides)
            trades, equity = simulate(calls, px, start, end)
            trading.append({"model": mid, "name": m["name"], "variant": variant,
                            "signals": int(np.sum(np.asarray(sides) != 0)),
                            **trading_summary(trades, equity, factors, frame)})
            all_trades += [{"model": mid, "variant": variant, **t} for t in trades]
            all_equity.append(equity.assign(model=mid, variant=variant))
            if mid == "original_ridge" and variant == "existing_rule":
                # Restrict prices to the simulated period only to speed up the original simulator.
                window = prices[(prices.date >= start) & (prices.date <= end)]
                original = sim.simulate(calls, window)
                ot = original["trades"]
                same_trades = [(t["event_id"], t["side"]) for t in ot] == [(t["event_id"], t["side"]) for t in trades]
                diff = abs(original["equity"][-1]["equity"] - float(equity.loc[equity.date == pd.Timestamp(original["equity"][-1]["date"]), "equity"].iloc[0]))
                verification.append({"check": "Separate simulator versus eventkit.sim.simulate",
                                     "max_difference": float(diff), "passed": bool(same_trades and diff < 1e-6)})
    calls = make_calls(frame, np.ones(len(frame), int))
    trades, equity = simulate(calls, px, start, end)
    trading.append({"model": "always_long", "name": "Always long", "variant": "reference",
                    "signals": len(frame), **trading_summary(trades, equity, factors, frame)})
    trading = pd.DataFrame(trading)
    all_trades = pd.DataFrame(all_trades)
    save(out, "trading_metrics", trading)
    save(out, "trades", all_trades)
    save(out, "daily_equity", pd.concat(all_equity, ignore_index=True))

    print("Checking concentration", flush=True)
    focus = [p for p in pairs if p[2] == "primary"]
    conc, conc_detail = concentration(ev, focus)
    save(out, "concentration", conc)
    save(out, "concentration_details", conc_detail)

    breakdown = []
    for label in ("ticker", "quarter"):
        for g, idx in frame.groupby(label).indices.items():
            for s in ("A", "B", "C", "D"):
                mid = f"ridge_{s}"
                sc = scores[mid]
                t = all_trades[(all_trades.model == mid) & (all_trades.variant == "existing_rule") &
                               all_trades.event_id.isin(frame.event_id.iloc[idx])]
                breakdown.append({
                    "group_type": label, "group": g, "model": mid, "events": len(idx),
                    "accuracy": float((sc["call"][idx] == ev.up[idx]).mean()),
                    "roc_auc": subset_metric(ev, idx, mid, "roc_auc"),
                    "same_day_rank_corr": subset_metric(ev, idx, mid, "same_day_rank_corr"),
                    "brier": float(np.mean((sc["probability"][idx] - ev.up[idx]) ** 2)),
                    "trades": len(t), "pnl_usd": float(t.pnl.sum()),
                })
    breakdown = pd.DataFrame(breakdown)
    save(out, "by_company_and_quarter", breakdown)

    pnl_rows = []
    for m in PLAN:
        t = all_trades[(all_trades.model == m["id"]) & (all_trades.variant == "existing_rule")].copy()
        if t.empty:
            continue
        t["week"] = pd.to_datetime(t.entry).dt.strftime("%G-W%V")
        t["quarter"] = pd.to_datetime(t.entry).dt.to_period("Q").astype(str)
        total = float(t.pnl.sum())
        rec = {"model": m["id"], "total_pnl_usd": total}
        for label in ("ticker", "week", "quarter"):
            g = t.groupby(label).pnl.sum().sort_values(ascending=False)
            rec[f"top_{label}"] = str(g.index[0])
            rec[f"top_{label}_pnl_usd"] = float(g.iloc[0])
            rec[f"top_two_{label}_pnl_usd"] = float(g.iloc[:2].sum())
            rec[f"pnl_without_top_two_{label}_usd"] = float(total - g.iloc[:2].sum())
        pnl_rows.append(rec)
    pnl = pd.DataFrame(pnl_rows)
    save(out, "pnl_concentration", pnl)

    print("Auditing leakage", flush=True)
    filing_audit = pd.read_csv(out / "filing_provenance.csv")
    checks, audited = audit_timing(ready, frame, events, prices, filing_audit, training)
    save(out, "leakage_checks", checks)
    save(out, "training_audit", training)
    look = lookahead_test(events, prices, universe, proxies, ready, predictions)
    save(out, "lookahead_test", look)

    print("Refitting bootstrap sensitivity", flush=True)
    refits, refit_diff = refit_sensitivity(ready, frame, ev)
    verification.append({"check": "Weighted ridge with unit weights versus primary ridge",
                         "max_difference": float(refit_diff), "passed": bool(refit_diff < 1e-9)})
    save(out, "refit_bootstrap_draws", refits)
    refit_summary = []
    for (mode, comp, metric), g in refits.groupby(["mode", "comparison", "metric"], sort=False):
        v = g.difference.to_numpy(float)
        v = v[np.isfinite(v)]
        refit_summary.append({
            "mode": mode, "comparison": comp, "metric": metric, "draws": len(v),
            "mean": float(v.mean()), "sd": float(v.std(ddof=1)),
            "p2_5": float(np.percentile(v, 2.5)), "p97_5": float(np.percentile(v, 97.5)),
            "p0_5": float(np.percentile(v, .5)), "p99_5": float(np.percentile(v, 99.5)),
        })
    refit_summary = pd.DataFrame(refit_summary)
    save(out, "refit_bootstrap_summary", refit_summary)

    verification = pd.DataFrame(verification)
    save(out, "verification", verification)
    pred_out = predictions.merge(
        frame[["event_id", "ticker", "quarter", "available_at", "decision_at", "entry_at", "exit_at",
               "y_abn_5", "y_raw_5", "y_sector_5", "round_trip_cost"]],
        on="event_id", how="left", validate="many_to_one")
    save(out, "predictions", pred_out)

    before = json.loads((out / "existing_files_before.json").read_text())
    after = existing_files()
    changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
    dump(out / "preservation_check.json", {
        "files_checked": len(before), "changed_added_or_removed": changed,
        "finished_at_utc": datetime.now(timezone.utc).isoformat()})

    from reports.controlled_model_comparison_writer import write_report
    write_report(out, report, manifest)
    print(f"Wrote {report}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["freeze", "run"])
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()
    out = args.out.resolve() if args.out else DEFAULT_OUT
    report = DEFAULT_REPORT if args.out is None else out / "controlled_model_comparison.md"
    if args.action == "freeze":
        freeze(out)
    else:
        run(out, report)


if __name__ == "__main__":
    main()
