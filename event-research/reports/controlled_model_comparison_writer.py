"""Write the Markdown report for the controlled model comparison."""
import json

import numpy as np
import pandas as pd

METHOD = {
    "company": "Company only",
    "time_block": "Two-week block only",
    "quarter": "Quarter only",
    "two_way_product": "Two-way product",
    "two_way_inclusion_exclusion": "Two-way inclusion-exclusion",
}


def f(x, d=3):
    return "–" if x is None or pd.isna(x) else f"{x:.{d}f}"


def pct(x, d=2, sign=False):
    if x is None or pd.isna(x):
        return "–"
    return f"{100 * x:+.{d}f}%" if sign else f"{100 * x:.{d}f}%"


def val(metric, x):
    if metric in ("same_day_net_spread", "accuracy", "balanced_accuracy"):
        return pct(x, 2, True)
    return f(x)


def ci(metric, lo, hi):
    return f"[{val(metric, lo)}, {val(metric, hi)}]"


def table(head, rows):
    out = ["| " + " | ".join(map(str, head)) + " |", "| " + " | ".join(["---"] * len(head)) + " |"]
    out += ["| " + " | ".join(str(c).replace("|", "/") for c in r) + " |" for r in rows]
    return out + [""]


def short(mid):
    from reports.controlled_model_comparison_report import BY_ID
    if mid == "always_long":
        return "Always long"
    m = BY_ID[mid]
    if mid.startswith("original_"):
        return f"Original {m['arch']} (raw target)"
    if m["set"] in ("method_a", "rule", "base_rate"):
        return m["name"]
    return f"{m['arch']} {m['set']}"


def write_report(out, report, manifest):
    from reports import controlled_model_comparison_report as r

    rd = lambda n: pd.read_csv(out / f"{n}.csv")
    cfg = manifest["configuration"]
    direction = rd("directional_metrics").set_index("model")
    ranking = rd("ranking_metrics").set_index("model")
    trading = rd("trading_metrics")
    paired = rd("paired_comparisons")
    conc = rd("concentration")
    fs = rd("feature_summary").set_index("model")
    fd = rd("feature_details")
    checks = rd("leakage_checks")
    look = rd("lookahead_test")
    ver = rd("verification")
    preserve = json.loads((out / "preservation_check.json").read_text())

    def pair(a, b, metric, method="two_way_product"):
        q = paired[(paired.model == a) & (paired.baseline == b) &
                   (paired.metric == metric) & (paired.method == method)]
        return q.iloc[0]

    verdicts = []
    for a, b in r.PRIMARY_PAIRS:
        for metric in r.METRICS:
            ma, mb = f"ridge_{a}", f"ridge_{b}"
            p = pair(ma, mb, metric)
            c = conc[(conc.model == ma) & (conc.baseline == mb) & (conc.metric == metric)].iloc[0]
            others = paired[(paired.model == ma) & (paired.baseline == mb) & (paired.metric == metric)]
            agree = bool((others.ci99_low > 0).all())
            stable = bool(c.without_two_strongest_quarters > 0 and c.leave_one_company_out_min > 0)
            credible = bool(p.ci_full_bonferroni_low > 0 and agree and stable)
            if credible:
                status = "credible improvement"
            elif p.ci99_high < 0:
                status = "worse than comparison model"
            else:
                status = "inconclusive"
            verdicts.append({
                "comparison": f"{a} minus {b}", "metric": metric, "difference": p.difference,
                "ci99_low": p.ci99_low, "ci99_high": p.ci99_high,
                "full_low": p.ci_full_bonferroni_low, "full_high": p.ci_full_bonferroni_high,
                "status": status,
            })
    verdicts = pd.DataFrame(verdicts)
    r.save(out, "primary_verdicts", verdicts)

    def comparison_text(a, b):
        q = verdicts[verdicts.comparison == f"{a} minus {b}"]
        parts = []
        for x in q.itertuples():
            parts.append(f"{r.METRIC_NAMES[x.metric]} {val(x.metric, x.difference)} "
                         f"{ci(x.metric, x.ci99_low, x.ci99_high)}")
        good = [r.METRIC_NAMES[x.metric] for x in q.itertuples() if x.status == "credible improvement"]
        end = (" Credible improvement in " + ", ".join(good) + ".") if good else " No credible improvement."
        return "; ".join(parts) + "." + end

    def order(metric, ids, ascending=False):
        s = direction.loc[ids, metric] if metric in direction else ranking.loc[ids, metric]
        return " > ".join(short(i) for i in s.sort_values(ascending=ascending).index)

    original = [f"original_{a}" for a in r.ARCH] + ["method_a", "rule"]
    corrected = [f"{a}_A" for a in r.ARCH] + ["method_a", "rule"]

    def renamed(text):
        return text

    rank_changes = []
    for metric, label in (("roc_auc", "ROC-AUC"), ("accuracy", "Accuracy"),
                          ("rank_corr", "Same-day rank correlation"),
                          ("net_spread", "Same-day net spread")):
        source = direction if metric in ("roc_auc", "accuracy") else ranking
        def family(i):
            for a in r.ARCH:
                if i in (f"original_{a}", f"{a}_A"):
                    return r.ARCH_NAMES[a]
            return "Method A" if i == "method_a" else "Rule"

        def ordered(ids):
            ids = sorted(ids, key=lambda i: -source.at[i, metric])
            text = family(ids[0])
            for prev, cur in zip(ids, ids[1:]):
                tied = abs(source.at[prev, metric] - source.at[cur, metric]) < 1e-12
                text += (" = " if tied else " > ") + family(cur)
            return text

        before, after = ordered(original), ordered(corrected)
        rank_changes.append([label, before, after, "yes" if before != after else "no"])

    any_good = bool((verdicts.status == "credible improvement").any())
    final = (
        "At least one primary comparison meets the predefined criteria for an incremental improvement. "
        "Because this period had already been examined, that result remains exploratory."
        if any_good else
        "This analysis does not establish that filing-derived information adds predictive value beyond price, volume and timing. "
        "The primary results are inconclusive."
    )

    def extra(a, b):
        parts = []
        for metric in r.METRICS:
            x = pair(f"ridge_{a}", f"ridge_{b}", metric)
            parts.append(f"{r.METRIC_NAMES[metric]} {val(metric, x.difference)} "
                         f"{ci(metric, x.ci95_low, x.ci95_high)}")
        return "; ".join(parts) + "."

    positive = conc[conc.full_difference > 0]
    fragile = positive[(positive.without_two_strongest_quarters <= 0) |
                       (positive.leave_one_company_out_min <= 0)]
    L = [
        "# Controlled comparison: does filing information add predictive value?", "",
        f"**Final verdict: {final}**", "",
        "All findings are exploratory. The same 278 events had been examined before this analysis.", "",
        f"The configuration, feature lists, sample and input hashes were frozen at {manifest['frozen_at_utc']}, before fitting. "
        "See `controlled_model_comparison/preregistration.json`. "
        "Two preliminary runs in a temporary directory were used to find and fix implementation errors; "
        "the model specifications and primary comparisons were not changed after those runs.", "",
        "## Answers", "",
        "The differences below use the primary ridge model and 99% two-way intervals.", "",
        "1. **Target correction.** " + (
            "Correcting the training target changed the ordering of the existing models on: "
            + ", ".join(x[0] for x in rank_changes if x[3] == "yes") + ". "
            "Ridge and Bayes are nearly identical, so some changes are swaps between very close values."
            if any(x[3] == "yes" for x in rank_changes) else
            "Correcting the training target did not change the ordering of the existing models on the reported measures."),
        "2. **Fundamentals versus baseline (B − A).** " + comparison_text("B", "A") +
        " Exploratory (A + B) − A, with 95% intervals: " + extra("AB", "A"),
        "3. **Existing qualitative proxies.** C − A: " + comparison_text("C", "A") +
        " Exploratory (B + C) − B, with 95% intervals: " + extra("BC", "B") +
        " Exploratory D − (A + B), with 95% intervals: " + extra("D", "AB"),
        "4. **Combined model.** D − A: " + comparison_text("D", "A") + " D − B: " + comparison_text("D", "B"),
        "5. **Credibility, economic value and robustness.** " + (
            "See the verdict table and concentration analysis for the comparisons that passed."
            if any_good else
            "No primary improvement satisfies the predefined statistical and robustness criteria. "
            "A positive point estimate alone is not evidence of an edge."),
        f"6. **Concentration.** {len(positive)} of {len(conc)} primary differences are positive. "
        f"Of these, {len(fragile)} become zero or negative after removing the two strongest quarters or at least one company. "
        "See section 9.",
        "7. **Hypothesis to freeze.** Test one question on future events: does adding the existing fundamental fields to the "
        "price, volume and timing baseline (A + B versus A), with the same ridge penalty and walk-forward schedule, improve ROC-AUC? "
        "This is the smallest direct test of incremental filing information. Define the success criteria in advance, and do not "
        "switch to another feature set after seeing the new data.",
        "",
    ]

    L += ["## 1. Target audit", "",
          "The evaluation target is the stock return minus the SPY return, from the open after the reaction day to the close five trading sessions after entry. "
          "A positive label is a value above zero; zero or below is negative. The sample contains "
          f"{manifest['sample']['events']} events: {manifest['sample']['positive']} positive and {manifest['sample']['negative']} negative.", ""]
    L += table(["Location", "Finding"], [
        ["`eventkit/panel.py`, `build`", "Creates `y_raw_5`, the raw stock return."],
        ["`eventkit/regress.py`, `build_panel`; `eventkit/market.py`, `abnormal`", "Creates `y_abn_5`, the SPY-adjusted return."],
        ["`eventkit/strategies.py`, `ridge_decision`, `bayes_decision`, `ml_decision`", "Read `y_raw_5` as the training target. This is where the mismatch occurs."],
        ["`eventkit/compare.py`, `_rule_history_before`", "The rule strategy's confidence uses raw returns. Its trading side comes from fixed rules and does not use a fitted return target."],
        ["`eventkit/regress.py`, `fit`, `run`, `validation`", "Method A and the quarterly validation already use `y_abn_5`."],
        ["`eventkit/sim.py`, `metrics`", "The saved simulator Brier score evaluates whether an executed trade was profitable, using the strategy's side-specific probability."],
    ])
    L += ["Other differences found:", "",
          "- **Target construction.** The panel counts sessions on the union of all price dates, while `market.window_return` counts sessions on each ticker's own dates. Both targets were recomputed for every panel event; see the audit below.",
          "- **Features.** The strategies use nine features. Method A uses seven, omitting `spy_trend` and `high_vol`. The previous diagnostic's price/volume baseline omitted `days_since_prior`. Baseline A here uses all nine strategy features.",
          "- **Training samples.** The strategies require complete strategy features, raw returns, costs and capacity. Method A's original panel does not require all of those fields. This analysis uses one common panel.",
          "- **Retraining.** The strategies refit for every event. The original Method A splits once at 2025-09-30, and the validation model refits quarterly. Method A is shown here on the same event-by-event schedule as the other models.",
          "- **Regularization and preprocessing.** Strategy ridge uses a penalty of 1 and no clipping. The existing fundamentals validation ridge uses a penalty of 20, clips standardized values at ±5, and imputes training means.",
          "- **Prediction timing.** All evaluated models decide at the reaction-day close. The simulator enters at the next open.", "",
          "## 2. Model definitions and differences from the original experiment", ""]
    L += table(["Set", "Features", "Count"], [[r.SET_NAMES[k], ", ".join(f"`{x}`" for x in v), len(v)]
                                              for k, v in r.SETS.items()])
    L += [
        "C consists of **existing qualitative proxies**: textual novelty relative to the company's earlier releases, and the tone and event types produced by the existing keyword rules. "
        "Tone is encoded as +1, 0 or −1, and each detected event type as an indicator. These proxies do not comprehensively measure management outlook, demand, operational constraints, risks or supply-chain developments. "
        "The dataset has no dedicated backlog field. Detailed LLM extractions were not used.", "",
        "Ridge is the primary architecture. Bayesian and gradient-boosting models are secondary. All use their existing hyperparameters and the same expanding training rule: "
        "a training event must exit before the current reaction day, and at least 60 completed events are required.", "",
        "**Changes from the original experiment**", "",
        "- Training targets changed from raw returns to SPY-adjusted returns.",
        "- Filing feature sets were added. Missing filing values are filled with the mean observed in the current training set, or zero if the feature has no training observations. No clipping was added.",
        "- Probabilities for Brier scores are normal probabilities that the adjusted return is positive. Ridge and ML use training-residual dispersion; Bayes uses its predictive variance.",
        "- Separate implementations in the new analysis file accept different feature lists. They were checked against the existing functions.",
        "- Trading uses each architecture's existing rule. A secondary trading table trades the sign of every forecast.", "",
        "## 3. Feature coverage and preprocessing", "",
        "Sparse means missing for more than half of the evaluated events. Every model still predicts all 278 events after training-only imputation.", ""]
    main_ids = [f"ridge_{s}" for s in r.SETS]
    L += table(["Ridge model", "Features", "All features observed", "At least one observed", "Missing cells", "Sparse features", "Constant features"], [
        [short(i), int(fs.at[i, "features"]), int(fs.at[i, "events_all_features_observed"]),
         int(fs.at[i, "events_any_feature_observed"]), pct(fs.at[i, "missing_cell_share"], 1),
         fs.at[i, "sparse_features"] if isinstance(fs.at[i, "sparse_features"], str) else "–",
         fs.at[i, "constant_features"] if isinstance(fs.at[i, "constant_features"], str) else "–"]
        for i in main_ids])
    d = fd[fd.model == "ridge_D"]
    L += table(["Feature", "Observed", "Missing", "Missing %", "Training fits with constant feature", "Training fits with no observations"], [
        [f"`{x.feature}`", x.evaluation_observed, x.evaluation_missing, pct(x.evaluation_missing_share, 1),
         int(x.constant_fits), int(x.all_missing_fits)] for x in d.itertuples()])

    L += ["## 4. Directional prediction", "",
          "Intervals are 95% two-way bootstrap intervals. The rule's abstentions use the historical base-rate class; no comparable directional probability is defined for the rule.", ""]
    rows = []
    for i, x in direction.iterrows():
        rows.append([short(i), f"{f(x.roc_auc)} [{f(x.roc_auc_ci95_low)}, {f(x.roc_auc_ci95_high)}]",
                     pct(x.accuracy, 1), pct(x.balanced_accuracy, 1), f(x.brier, 4)])
    L += table(["Model", "ROC-AUC", "Accuracy", "Balanced accuracy", "Brier score"], rows)

    L += ["**Ordering before and after correcting the training target**", ""]
    L += table(["Measure", "Original raw-return training", "SPY-adjusted training", "Changed"], rank_changes)

    cal = rd("calibration")
    L += ["**Calibration.** With 278 events, only three equal-sized groups are shown. These are coarse checks.", ""]
    rows = []
    for i in [f"ridge_{s}" for s in "ABCD"] + ["base_rate"]:
        q = cal[cal.model == i]
        rows.append([short(i)] + [f"{pct(x.mean_predicted_probability, 1)} / {pct(x.observed_positive_share, 1)}"
                                  for x in q.itertuples()])
    L += table(["Model", "Low: predicted / observed", "Middle: predicted / observed", "High: predicted / observed"], rows)

    L += ["## 5. Same-day cross-sectional ranking", "",
          "Groups contain events on the same reaction day, with at least two events. Each side holds the top or bottom third, at least one event, with equal weights. "
          "Ties split positions fractionally. If all scores on a day are identical, that day has no portfolio. Portfolio events are all events on days where a portfolio was formed. Long and short columns are average SPY-adjusted returns of the selected events before costs.", ""]
    rows = []
    for i, x in ranking.iterrows():
        rows.append([short(i), f"{int(x.eligible_days)} / {int(x.eligible_events)}",
                     f"{int(x.portfolio_days)} / {int(x.portfolio_events)}",
                     f"{f(x.rank_corr)} [{f(x.rank_corr_ci95_low)}, {f(x.rank_corr_ci95_high)}]",
                     pct(x.long_gross, 2, True), pct(x.short_leg_gross, 2, True),
                     pct(x.gross_spread, 2, True),
                     f"{pct(x.net_spread, 2, True)} [{pct(x.net_spread_ci95_low, 2, True)}, {pct(x.net_spread_ci95_high, 2, True)}]"])
    L += table(["Model", "Eligible days / events", "Portfolio days / events", "Rank correlation",
                "Long", "Short leg", "Gross spread", "Net spread"], rows)
    L += ["The historical base rate is constant within a day, so it cannot rank same-day events.", ""]

    L += ["## 6. Trading performance", "",
          "These simulations use the existing capital, position sizing, cash limits and transaction costs. Returns are raw portfolio returns. "
          "Trade means and medians are net returns per executed trade. Turnover is total entry and exit notional divided by average equity over the full period. "
          "SPY beta is estimated from daily portfolio returns. Sector beta is the additional loading on the equal-weighted universe return minus SPY.", ""]
    for variant, title in (("existing_rule", "Existing trading rules"), ("sign_every_event", "Secondary: trade the forecast sign on every event")):
        L += [f"**{title}**", ""]
        q = trading[(trading.variant == variant) | ((trading.variant == "reference") & (variant == "existing_rule"))]
        L += table(["Model", "Trades", "Mean trade", "Median trade", "Cumulative", "Sharpe", "Max drawdown",
                    "Turnover", "SPY beta", "Sector beta", "Avg. net exposure"], [
            [short(x.model), x.trades, pct(x.mean_trade_net, 2, True), pct(x.median_trade_net, 2, True),
             pct(x.cumulative_return, 1, True), f(x.sharpe, 2), pct(x.max_drawdown, 1),
             f(x.turnover, 1), f(x.spy_beta, 2), f(x.sector_beta, 2), pct(x.average_net_exposure, 1, True)]
            for x in q.itertuples()])
    L += ["The simulator can skip trades because of cash limits or an existing position in the same company. "
          "The historical base rate is a probability benchmark and has no trading rule. "
          "Directional accuracy, ranking and trading profit are separate outcomes.", "",
          "**Adjusted trade returns, existing rules.** Each value is the trade direction multiplied by the adjusted stock return, less the stock's round-trip cost.", ""]
    q = trading[(trading.variant == "existing_rule") & trading.model.isin([f"ridge_{s}" for s in "ABCD"])]
    L += table(["Model", "Mean raw trade", "Mean SPY-adjusted trade", "Mean sector-adjusted trade"], [
        [short(x.model), pct(x.mean_trade_net, 2, True), pct(x.mean_trade_spy_adjusted_net, 2, True),
         pct(x.mean_trade_sector_adjusted_net, 2, True)] for x in q.itertuples()])

    L += ["## 7. Paired comparisons", "",
          f"The primary family contains four ridge comparisons and three metrics, or {r.N_PRIMARY} tests. "
          "The requested 99% intervals retain the previous convention, which corresponds to a Bonferroni correction for five tests. "
          f"A full Bonferroni correction for 12 tests requires {100 * r.FULL_LEVEL:.3f}% intervals, also shown below. "
          "Every model and its comparison use identical resamples.", ""]
    L += table(["Comparison", "Metric", "Difference", "99% interval", f"{100 * r.FULL_LEVEL:.3f}% interval", "Verdict"], [
        [x.comparison, r.METRIC_NAMES[x.metric], val(x.metric, x.difference),
         ci(x.metric, x.ci99_low, x.ci99_high), ci(x.metric, x.full_low, x.full_high), x.status]
        for x in verdicts.itertuples()])

    L += ["**Sensitivity to the resampling method.** Each cell is a 99% interval for the paired difference.", ""]
    rows = []
    for a, b in r.PRIMARY_PAIRS:
        for metric in r.METRICS:
            rows.append([f"{a} − {b}", r.METRIC_NAMES[metric]] + [
                ci(metric, pair(f"ridge_{a}", f"ridge_{b}", metric, m).ci99_low,
                   pair(f"ridge_{a}", f"ridge_{b}", metric, m).ci99_high) for m in METHOD])
    L += table(["Comparison", "Metric"] + list(METHOD.values()), rows)

    L += ["**Secondary and exploratory comparisons.** These do not determine the primary verdict.", ""]
    rows = []
    q = paired[(paired.method == "two_way_product") & (paired.role != "primary") & paired.metric.isin(r.METRICS)]
    for (a, b, role), g in q.groupby(["model", "baseline", "role"], sort=False):
        cells = []
        for metric in r.METRICS:
            x = g[g.metric == metric].iloc[0]
            cells.append(f"{val(metric, x.difference)} {ci(metric, x.ci95_low, x.ci95_high)}")
        rows.append([f"{short(a)} − {short(b)}", role] + cells)
    L += table(["Comparison", "Type", "ROC-AUC, 95%", "Rank correlation, 95%", "Net spread, 95%"], rows)

    L += ["## 8. Assessment of the bootstrap", "",
          "The previous two-way bootstrap independently resamples companies and fixed 14-day blocks and multiplies their counts. "
          "It preserves dependence within companies and within time blocks, but multiplying two random counts adds substantial noise. "
          "An event is dropped whenever either its company or its block is not drawn.", ""]
    bd = rd("bootstrap_diagnostics")
    L += table(["Method", "Mean total weight", "Events with zero weight", "Max weight", "Mean effective events", "Mean same-day portfolios lost"], [
        [METHOD.get(x.method, "Company-time intersection"), f(x.mean_total_weight, 1), pct(x.zero_weight_share, 1),
         f(x.maximum_event_weight, 0), f(x.mean_effective_events, 1),
         f"{f(x.mean_same_day_groups_lost, 1)} of {x.same_day_groups}"] for x in bd.itertuples()])

    ab = rd("bootstrap_sensitivity")
    rows = []
    for metric in r.METRICS:
        for i in ["ridge_A", "ridge_D"]:
            rows.append([short(i), r.METRIC_NAMES[metric]] + [
                ci(metric, *(lambda z: (z.ci95_low, z.ci95_high))(
                    ab[(ab.model == i) & (ab.metric == metric) & (ab.method == m)].iloc[0]))
                for m in METHOD])
    L += table(["Model", "Metric, 95%"] + list(METHOD.values()), rows)
    L += [
        "- **Company only:** keeps all events of a company together, but ignores shared shocks across companies at the same time.",
        "- **Two-week block only:** keeps contemporaneous events together, but ignores repeated observations of the same company and dependence across block boundaries.",
        "- **Quarter only:** allows longer periods of dependence. There are only ten quarters, two of them very small, so these intervals are unstable.",
        "- **Two-way product:** accounts for both dimensions and is retained for continuity. It tends to be conservative and can shift the bootstrap distribution.",
        "- **Two-way inclusion-exclusion:** combines company and time variances and subtracts their intersection. Following the existing inference code, the variance is never set below either one-way variance. It uses a normal approximation.",
        "- **All main intervals:** reuse fixed forecasts. They omit uncertainty from retraining, feature construction, data revisions and earlier research choices.", "",
        f"**Refitting sensitivity.** The four primary ridge models were refitted in {r.REFIT_DRAWS} two-way resamples. "
        "\"Training only\" changes the training history and evaluates on the original events. \"Training and evaluation\" applies the same weights to both. "
        "With 100 draws, the 99% tails are very imprecise; this is a supplementary check.", ""]
    ref = rd("refit_bootstrap_summary")
    L += table(["Comparison", "Metric", "Mode", "Mean difference", "Standard deviation", "95% interval"], [
        [x.comparison, r.METRIC_NAMES[x.metric], x.mode.replace("_", " "), val(x.metric, x.mean),
         pct(x.sd, 2) if x.metric == "same_day_net_spread" else f(x.sd),
         ci(x.metric, x.p2_5, x.p97_5)] for x in ref.itertuples()])

    L += ["## 9. Leakage and robustness audit", ""]
    L += table(["Check", "Violations", "Checked", "Status", "Detail"], [
        [x.check, x.violations, x.checked, x.status, x.detail] for x in checks.itertuples()])
    prov = rd("filing_provenance")
    sample = rd("frozen_sample")
    linked = sample[sample.evaluated].merge(prov, on="event_id")
    late = linked[pd.to_datetime(linked.linked_latest_public_at, utc=True) >=
                  pd.to_datetime(linked.decision_at, utc=True)]
    for x in late.itertuples():
        L += [f"**Linked-filing exception:** {x.ticker}, event `{x.event_id}`, had a linked filing public at "
              f"{x.linked_latest_public_at}, after the decision at {x.decision_at}. "
              f"The model inputs were taken from the primary filing {x.accession}, public at {x.sec_public_at}. "
              "The later filing is recorded as event metadata and was not used to construct this event's model inputs.", ""]

    L += ["**Future-data perturbation test.** Prices after each cutoff, filing features of later events, and outcomes not yet matured were changed.", ""]
    L += table(["Cutoff", "Forecasts checked", "Max feature difference", "Max forecast difference", "Passed"], [
        [x.cutoff, x.forecasts_checked, f(x.max_feature_difference, 6), f(x.max_forecast_difference, 6), x.passed]
        for x in look.itertuples()])
    tr = rd("training_audit")
    L += [
        f"- Training sets range from {int(tr.n_train.min())} to {int(tr.n_train.max())} events. "
        "Events whose holding periods had not ended before the decision day were excluded from training.",
        "- Standardization, imputation and model fitting use only the current training events. No feature selection was performed.",
        "- Company history enters through earlier releases of the same company and through earlier completed training events. No company identifier is used as a model feature.",
        "- Historical filing availability is reconstructed from SEC timestamps plus an assumed delay. The cache does not prove the exact time each document was disseminated.",
        "- The universe and peer groups are current. Delisted or removed companies are absent, which can bias all models and their differences. The size of this bias cannot be measured with the available data.",
        "- Yahoo prices are adjusted retrospectively. Ratios should be largely unaffected by proportional adjustments, but the data are not a point-in-time price archive.", "",
        "**Concentration of primary differences.** The two strongest periods are those whose individual removal most reduces the difference. "
        "This removal is a stress test; all main results retain every event.", ""]
    L += table(["Comparison", "Metric", "Full difference", "Without two strongest quarters", "Quarters removed",
                "Without two strongest weeks", "Leave-one-company-out range"], [
        [f"{x.model[6:]} − {x.baseline[6:]}", r.METRIC_NAMES[x.metric], val(x.metric, x.full_difference),
         val(x.metric, x.without_two_strongest_quarters), x.two_strongest_quarters,
         val(x.metric, x.without_two_strongest_weeks),
         f"{val(x.metric, x.leave_one_company_out_min)} to {val(x.metric, x.leave_one_company_out_max)}"]
        for x in conc.itertuples()])

    pnl = rd("pnl_concentration")
    L += ["**Concentration of trading profit, existing rules.**", ""]
    L += table(["Model", "Total P&L", "Top two companies", "Top two weeks", "Top two quarters", "P&L without top two weeks"], [
        [short(x.model), f"${x.total_pnl_usd:,.0f}", f"${x.top_two_ticker_pnl_usd:,.0f}",
         f"${x.top_two_week_pnl_usd:,.0f}", f"${x.top_two_quarter_pnl_usd:,.0f}",
         f"${x.pnl_without_top_two_week_usd:,.0f}"]
        for x in pnl.itertuples() if x.model in [f"ridge_{s}" for s in "ABCD"]])

    bd2 = rd("by_company_and_quarter")
    q = bd2[bd2.group_type == "quarter"]
    L += ["**By quarter.** Company-level results are in `by_company_and_quarter.csv`.", ""]
    rows = []
    for quarter in sorted(q.group.unique()):
        g = q[q.group == quarter].set_index("model")
        rows.append([quarter, int(g.events.iloc[0])] +
                    [f(g.at[f"ridge_{s}", "roc_auc"], 2) for s in "ABCD"] +
                    [f"${g.at[f'ridge_{s}', 'pnl_usd']:,.0f}" for s in "ABCD"])
    L += table(["Quarter", "Events", "A AUC", "B AUC", "C AUC", "D AUC", "A P&L", "B P&L", "C P&L", "D P&L"], rows)

    L += ["## 10. Verification", ""]
    L += table(["Check", "Maximum difference", "Passed"], [
        [x.check, f"{x.max_difference:.3g}", x.passed] for x in ver.itertuples()])
    L += [f"Existing files checked: {preserve['files_checked']}. Changed, added or removed: {len(preserve['changed_added_or_removed'])}.", "",
          "## 11. Limitations and unresolved issues", "",
          "- The evaluation period is not a fresh holdout. Events after 2026-09-30 were not used.",
          "- C is a limited set of existing qualitative proxies. This test cannot determine the value of a comprehensive qualitative analysis of filings.",
          "- Several fundamental fields are sparse, especially orders. Backlog and analyst-consensus surprises are unavailable across the full sample.",
          "- B and C are standalone filing models. Their comparison with A does not directly measure the gain from adding one filing source to A; the exploratory A + B and A + C models address that question.",
          "- D − B adds both market information and qualitative proxies to B, so it does not isolate qualitative information.",
          "- Borrowing costs, hedge costs and market impact beyond the existing cost estimate are excluded.",
          "- The sample is small, and many related models have been examined on it over time.", "",
          "## 12. Final verdict", "", final, ""]
    with open(report, "x", encoding="utf-8") as handle:
        handle.write("\n".join(L))
