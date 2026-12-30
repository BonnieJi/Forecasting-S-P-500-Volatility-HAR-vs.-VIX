# Controlled comparison: does filing information add predictive value?

**Final verdict: This analysis does not establish that filing-derived information adds predictive value beyond price, volume and timing. The primary results are inconclusive.**

All findings are exploratory. The same 278 events had been examined before this analysis.

The configuration, feature lists, sample and input hashes were frozen at 2026-12-28T06:41:56.800088+00:00, before fitting. See `controlled_model_comparison/preregistration.json`. Two preliminary runs in a temporary directory were used to find and fix implementation errors; the model specifications and primary comparisons were not changed after those runs.

## Answers

The differences below use the primary ridge model and 99% two-way intervals.

1. **Target correction.** Correcting the training target changed the ordering of the existing models on: ROC-AUC, Accuracy, Same-day rank correlation, Same-day net spread. Ridge and Bayes are nearly identical, so some changes are swaps between very close values.
2. **Fundamentals versus baseline (B − A).** ROC-AUC -0.090 [-0.318, 0.154]; Same-day rank correlation 0.134 [-0.500, 0.718]; Same-day net long-short spread +0.67% [-12.48%, +8.57%]. No credible improvement. Exploratory (A + B) − A, with 95% intervals: ROC-AUC -0.020 [-0.109, 0.083]; Same-day rank correlation 0.111 [-0.202, 0.407]; Same-day net long-short spread +1.30% [-1.77%, +5.89%].
3. **Existing qualitative proxies.** C − A: ROC-AUC -0.119 [-0.337, 0.145]; Same-day rank correlation -0.094 [-0.825, 0.596]; Same-day net long-short spread -1.54% [-15.19%, +9.83%]. No credible improvement. Exploratory (B + C) − B, with 95% intervals: ROC-AUC -0.027 [-0.128, 0.075]; Same-day rank correlation -0.195 [-0.529, 0.131]; Same-day net long-short spread -0.75% [-7.11%, +7.84%]. Exploratory D − (A + B), with 95% intervals: ROC-AUC -0.043 [-0.118, 0.031]; Same-day rank correlation -0.203 [-0.474, 0.063]; Same-day net long-short spread -1.41% [-4.51%, +0.96%].
4. **Combined model.** D − A: ROC-AUC -0.063 [-0.213, 0.103]; Same-day rank correlation -0.092 [-0.574, 0.422]; Same-day net long-short spread -0.11% [-5.49%, +7.71%]. No credible improvement. D − B: ROC-AUC 0.027 [-0.153, 0.212]; Same-day rank correlation -0.226 [-0.675, 0.392]; Same-day net long-short spread -0.78% [-6.45%, +13.38%]. No credible improvement.
5. **Credibility, economic value and robustness.** No primary improvement satisfies the predefined statistical and robustness criteria. A positive point estimate alone is not evidence of an edge.
6. **Concentration.** 3 of 12 primary differences are positive. Of these, 2 become zero or negative after removing the two strongest quarters or at least one company. See section 9.
7. **Hypothesis to freeze.** Test one question on future events: does adding the existing fundamental fields to the price, volume and timing baseline (A + B versus A), with the same ridge penalty and walk-forward schedule, improve ROC-AUC? This is the smallest direct test of incremental filing information. Define the success criteria in advance, and do not switch to another feature set after seeing the new data.

## 1. Target audit

The evaluation target is the stock return minus the SPY return, from the open after the reaction day to the close five trading sessions after entry. A positive label is a value above zero; zero or below is negative. The sample contains 278 events: 126 positive and 152 negative.

| Location | Finding |
| --- | --- |
| `eventkit/panel.py`, `build` | Creates `y_raw_5`, the raw stock return. |
| `eventkit/regress.py`, `build_panel`; `eventkit/market.py`, `abnormal` | Creates `y_abn_5`, the SPY-adjusted return. |
| `eventkit/strategies.py`, `ridge_decision`, `bayes_decision`, `ml_decision` | Read `y_raw_5` as the training target. This is where the mismatch occurs. |
| `eventkit/compare.py`, `_rule_history_before` | The rule strategy's confidence uses raw returns. Its trading side comes from fixed rules and does not use a fitted return target. |
| `eventkit/regress.py`, `fit`, `run`, `validation` | Method A and the quarterly validation already use `y_abn_5`. |
| `eventkit/sim.py`, `metrics` | The saved simulator Brier score evaluates whether an executed trade was profitable, using the strategy's side-specific probability. |

Other differences found:

- **Target construction.** The panel counts sessions on the union of all price dates, while `market.window_return` counts sessions on each ticker's own dates. Both targets were recomputed for every panel event; see the audit below.
- **Features.** The strategies use nine features. Method A uses seven, omitting `spy_trend` and `high_vol`. The previous diagnostic's price/volume baseline omitted `days_since_prior`. Baseline A here uses all nine strategy features.
- **Training samples.** The strategies require complete strategy features, raw returns, costs and capacity. Method A's original panel does not require all of those fields. This analysis uses one common panel.
- **Retraining.** The strategies refit for every event. The original Method A splits once at 2025-09-30, and the validation model refits quarterly. Method A is shown here on the same event-by-event schedule as the other models.
- **Regularization and preprocessing.** Strategy ridge uses a penalty of 1 and no clipping. The existing fundamentals validation ridge uses a penalty of 20, clips standardized values at ±5, and imputes training means.
- **Prediction timing.** All evaluated models decide at the reaction-day close. The simulator enters at the next open.

## 2. Model definitions and differences from the original experiment

| Set | Features | Count |
| --- | --- | --- |
| A: price, volume and timing | `reaction_abn`, `sector_abn`, `log_volume_ratio`, `log_adv`, `prior_vol`, `runup_abn`, `days_since_prior`, `spy_trend`, `high_vol` | 9 |
| B: filing fundamentals | `revenue_yoy_pct`, `eps_change`, `gross_margin`, `gross_margin_change_bps`, `operating_margin`, `operating_margin_change_bps`, `revenue_vs_own_guidance_pct`, `guided_next_quarter_growth_pct`, `full_year_guidance_change_pct`, `guidance_sign`, `order_value_to_revenue` | 11 |
| C: existing qualitative proxies | `event_novelty`, `proxy_tone`, `proxy_type_guidance`, `proxy_type_earnings`, `proxy_type_capex`, `proxy_type_contract`, `proxy_type_export_control`, `proxy_type_disruption` | 8 |
| D: combined A + B + C | `reaction_abn`, `sector_abn`, `log_volume_ratio`, `log_adv`, `prior_vol`, `runup_abn`, `days_since_prior`, `spy_trend`, `high_vol`, `revenue_yoy_pct`, `eps_change`, `gross_margin`, `gross_margin_change_bps`, `operating_margin`, `operating_margin_change_bps`, `revenue_vs_own_guidance_pct`, `guided_next_quarter_growth_pct`, `full_year_guidance_change_pct`, `guidance_sign`, `order_value_to_revenue`, `event_novelty`, `proxy_tone`, `proxy_type_guidance`, `proxy_type_earnings`, `proxy_type_capex`, `proxy_type_contract`, `proxy_type_export_control`, `proxy_type_disruption` | 28 |
| B without orders (exploratory) | `revenue_yoy_pct`, `eps_change`, `gross_margin`, `gross_margin_change_bps`, `operating_margin`, `operating_margin_change_bps`, `revenue_vs_own_guidance_pct`, `guided_next_quarter_growth_pct`, `full_year_guidance_change_pct`, `guidance_sign` | 10 |
| D without orders (exploratory) | `reaction_abn`, `sector_abn`, `log_volume_ratio`, `log_adv`, `prior_vol`, `runup_abn`, `days_since_prior`, `spy_trend`, `high_vol`, `revenue_yoy_pct`, `eps_change`, `gross_margin`, `gross_margin_change_bps`, `operating_margin`, `operating_margin_change_bps`, `revenue_vs_own_guidance_pct`, `guided_next_quarter_growth_pct`, `full_year_guidance_change_pct`, `guidance_sign`, `event_novelty`, `proxy_tone`, `proxy_type_guidance`, `proxy_type_earnings`, `proxy_type_capex`, `proxy_type_contract`, `proxy_type_export_control`, `proxy_type_disruption` | 27 |
| A + B (exploratory) | `reaction_abn`, `sector_abn`, `log_volume_ratio`, `log_adv`, `prior_vol`, `runup_abn`, `days_since_prior`, `spy_trend`, `high_vol`, `revenue_yoy_pct`, `eps_change`, `gross_margin`, `gross_margin_change_bps`, `operating_margin`, `operating_margin_change_bps`, `revenue_vs_own_guidance_pct`, `guided_next_quarter_growth_pct`, `full_year_guidance_change_pct`, `guidance_sign`, `order_value_to_revenue` | 20 |
| A + C (exploratory) | `reaction_abn`, `sector_abn`, `log_volume_ratio`, `log_adv`, `prior_vol`, `runup_abn`, `days_since_prior`, `spy_trend`, `high_vol`, `event_novelty`, `proxy_tone`, `proxy_type_guidance`, `proxy_type_earnings`, `proxy_type_capex`, `proxy_type_contract`, `proxy_type_export_control`, `proxy_type_disruption` | 17 |
| B + C (exploratory) | `revenue_yoy_pct`, `eps_change`, `gross_margin`, `gross_margin_change_bps`, `operating_margin`, `operating_margin_change_bps`, `revenue_vs_own_guidance_pct`, `guided_next_quarter_growth_pct`, `full_year_guidance_change_pct`, `guidance_sign`, `order_value_to_revenue`, `event_novelty`, `proxy_tone`, `proxy_type_guidance`, `proxy_type_earnings`, `proxy_type_capex`, `proxy_type_contract`, `proxy_type_export_control`, `proxy_type_disruption` | 19 |

C consists of **existing qualitative proxies**: textual novelty relative to the company's earlier releases, and the tone and event types produced by the existing keyword rules. Tone is encoded as +1, 0 or −1, and each detected event type as an indicator. These proxies do not comprehensively measure management outlook, demand, operational constraints, risks or supply-chain developments. The dataset has no dedicated backlog field. Detailed LLM extractions were not used.

Ridge is the primary architecture. Bayesian and gradient-boosting models are secondary. All use their existing hyperparameters and the same expanding training rule: a training event must exit before the current reaction day, and at least 60 completed events are required.

**Changes from the original experiment**

- Training targets changed from raw returns to SPY-adjusted returns.
- Filing feature sets were added. Missing filing values are filled with the mean observed in the current training set, or zero if the feature has no training observations. No clipping was added.
- Probabilities for Brier scores are normal probabilities that the adjusted return is positive. Ridge and ML use training-residual dispersion; Bayes uses its predictive variance.
- Separate implementations in the new analysis file accept different feature lists. They were checked against the existing functions.
- Trading uses each architecture's existing rule. A secondary trading table trades the sign of every forecast.

## 3. Feature coverage and preprocessing

Sparse means missing for more than half of the evaluated events. Every model still predicts all 278 events after training-only imputation.

| Ridge model | Features | All features observed | At least one observed | Missing cells | Sparse features | Constant features |
| --- | --- | --- | --- | --- | --- | --- |
| ridge A | 9 | 278 | 278 | 0.0% | – | – |
| ridge B | 11 | 0 | 272 | 43.4% | revenue_vs_own_guidance_pct, guided_next_quarter_growth_pct, full_year_guidance_change_pct, guidance_sign, order_value_to_revenue | – |
| ridge C | 8 | 252 | 278 | 8.2% | – | proxy_type_export_control, proxy_type_disruption |
| ridge D | 28 | 0 | 278 | 19.4% | revenue_vs_own_guidance_pct, guided_next_quarter_growth_pct, full_year_guidance_change_pct, guidance_sign, order_value_to_revenue | proxy_type_export_control, proxy_type_disruption |
| ridge B_no_orders | 10 | 1 | 272 | 38.5% | revenue_vs_own_guidance_pct, guided_next_quarter_growth_pct, full_year_guidance_change_pct, guidance_sign | – |
| ridge D_no_orders | 27 | 1 | 278 | 16.7% | revenue_vs_own_guidance_pct, guided_next_quarter_growth_pct, full_year_guidance_change_pct, guidance_sign | proxy_type_export_control, proxy_type_disruption |
| ridge AB | 20 | 0 | 278 | 23.9% | revenue_vs_own_guidance_pct, guided_next_quarter_growth_pct, full_year_guidance_change_pct, guidance_sign, order_value_to_revenue | – |
| ridge AC | 17 | 252 | 278 | 3.9% | – | proxy_type_export_control, proxy_type_disruption |
| ridge BC | 19 | 0 | 278 | 28.6% | revenue_vs_own_guidance_pct, guided_next_quarter_growth_pct, full_year_guidance_change_pct, guidance_sign, order_value_to_revenue | proxy_type_export_control, proxy_type_disruption |

| Feature | Observed | Missing | Missing % | Training fits with constant feature | Training fits with no observations |
| --- | --- | --- | --- | --- | --- |
| `reaction_abn` | 278 | 0 | 0.0% | 0 | 0 |
| `sector_abn` | 278 | 0 | 0.0% | 0 | 0 |
| `log_volume_ratio` | 278 | 0 | 0.0% | 0 | 0 |
| `log_adv` | 278 | 0 | 0.0% | 0 | 0 |
| `prior_vol` | 278 | 0 | 0.0% | 0 | 0 |
| `runup_abn` | 278 | 0 | 0.0% | 0 | 0 |
| `days_since_prior` | 278 | 0 | 0.0% | 0 | 0 |
| `spy_trend` | 278 | 0 | 0.0% | 0 | 0 |
| `high_vol` | 278 | 0 | 0.0% | 0 | 0 |
| `revenue_yoy_pct` | 268 | 10 | 3.6% | 0 | 0 |
| `eps_change` | 255 | 23 | 8.3% | 0 | 0 |
| `gross_margin` | 197 | 81 | 29.1% | 0 | 0 |
| `gross_margin_change_bps` | 197 | 81 | 29.1% | 0 | 0 |
| `operating_margin` | 241 | 37 | 13.3% | 0 | 0 |
| `operating_margin_change_bps` | 241 | 37 | 13.3% | 0 | 0 |
| `revenue_vs_own_guidance_pct` | 110 | 168 | 60.4% | 0 | 0 |
| `guided_next_quarter_growth_pct` | 110 | 168 | 60.4% | 0 | 0 |
| `full_year_guidance_change_pct` | 27 | 251 | 90.3% | 0 | 0 |
| `guidance_sign` | 65 | 213 | 76.6% | 0 | 0 |
| `order_value_to_revenue` | 19 | 259 | 93.2% | 0 | 0 |
| `event_novelty` | 278 | 0 | 0.0% | 0 | 0 |
| `proxy_tone` | 252 | 26 | 9.4% | 0 | 0 |
| `proxy_type_guidance` | 252 | 26 | 9.4% | 0 | 0 |
| `proxy_type_earnings` | 252 | 26 | 9.4% | 0 | 0 |
| `proxy_type_capex` | 252 | 26 | 9.4% | 0 | 0 |
| `proxy_type_contract` | 252 | 26 | 9.4% | 30 | 0 |
| `proxy_type_export_control` | 252 | 26 | 9.4% | 278 | 0 |
| `proxy_type_disruption` | 252 | 26 | 9.4% | 278 | 0 |

## 4. Directional prediction

Intervals are 95% two-way bootstrap intervals. The rule's abstentions use the historical base-rate class; no comparable directional probability is defined for the rule.

| Model | ROC-AUC | Accuracy | Balanced accuracy | Brier score |
| --- | --- | --- | --- | --- |
| ridge A | 0.600 [0.471, 0.715] | 57.9% | 58.3% | 0.2545 |
| ridge B | 0.510 [0.393, 0.623] | 48.6% | 48.8% | 0.2675 |
| ridge C | 0.481 [0.358, 0.610] | 47.8% | 48.0% | 0.2776 |
| ridge D | 0.537 [0.409, 0.661] | 54.0% | 53.7% | 0.2860 |
| ridge B_no_orders | 0.507 [0.393, 0.620] | 49.6% | 49.9% | 0.2672 |
| ridge D_no_orders | 0.544 [0.422, 0.665] | 52.9% | 52.6% | 0.2791 |
| ridge AB | 0.580 [0.453, 0.697] | 59.4% | 59.6% | 0.2710 |
| ridge AC | 0.564 [0.436, 0.686] | 54.3% | 54.6% | 0.2710 |
| ridge BC | 0.482 [0.357, 0.606] | 49.3% | 49.3% | 0.2860 |
| bayes A | 0.600 [0.471, 0.715] | 57.9% | 58.3% | 0.2535 |
| bayes B | 0.511 [0.392, 0.625] | 50.7% | 51.0% | 0.2665 |
| bayes C | 0.481 [0.358, 0.610] | 47.8% | 48.0% | 0.2760 |
| bayes D | 0.537 [0.413, 0.658] | 54.3% | 54.2% | 0.2800 |
| bayes B_no_orders | 0.509 [0.392, 0.620] | 50.7% | 50.9% | 0.2656 |
| bayes D_no_orders | 0.542 [0.421, 0.660] | 53.6% | 53.4% | 0.2732 |
| ml A | 0.482 [0.373, 0.588] | 50.7% | 49.8% | 0.2625 |
| ml B | 0.443 [0.330, 0.572] | 47.8% | 48.1% | 0.2693 |
| ml C | 0.510 [0.398, 0.629] | 50.0% | 50.5% | 0.2578 |
| ml D | 0.462 [0.340, 0.581] | 47.1% | 47.0% | 0.2676 |
| ml B_no_orders | 0.443 [0.330, 0.572] | 47.8% | 48.1% | 0.2693 |
| ml D_no_orders | 0.462 [0.340, 0.581] | 47.1% | 47.0% | 0.2676 |
| Original ridge (raw target) | 0.586 [0.456, 0.701] | 55.8% | 57.1% | 0.2642 |
| Original bayes (raw target) | 0.585 [0.455, 0.701] | 55.8% | 57.1% | 0.2627 |
| Original ml (raw target) | 0.506 [0.392, 0.622] | 52.5% | 52.8% | 0.2659 |
| Method A / expanding OLS | 0.577 [0.452, 0.699] | 56.1% | 56.6% | 0.2577 |
| Rule strategy | 0.534 [0.418, 0.653] | 54.7% | 53.5% | – |
| Historical base rate | 0.444 [0.331, 0.584] | 50.0% | 47.3% | 0.2510 |

**Ordering before and after correcting the training target**

| Measure | Original raw-return training | SPY-adjusted training | Changed |
| --- | --- | --- | --- |
| ROC-AUC | Ridge > Bayes > Method A > Rule > ML | Bayes > Ridge > Method A > Rule > ML | yes |
| Accuracy | Method A > Ridge = Bayes > Rule > ML | Ridge = Bayes > Method A > Rule > ML | yes |
| Same-day rank correlation | Rule > ML > Ridge = Bayes > Method A | Rule > Method A > Ridge = Bayes > ML | yes |
| Same-day net spread | ML > Ridge = Bayes > Rule > Method A | Rule > ML > Ridge = Bayes > Method A | yes |

**Calibration.** With 278 events, only three equal-sized groups are shown. These are coarse checks.

| Model | Low: predicted / observed | Middle: predicted / observed | High: predicted / observed |
| --- | --- | --- | --- |
| ridge A | 36.7% / 33.3% | 51.5% / 44.6% | 71.6% / 58.1% |
| ridge B | 37.3% / 48.4% | 50.8% / 41.3% | 66.1% / 46.2% |
| ridge C | 35.1% / 50.5% | 50.2% / 41.3% | 66.2% / 44.1% |
| ridge D | 28.0% / 40.9% | 49.1% / 45.7% | 75.7% / 49.5% |
| Historical base rate | 44.7% / 51.6% | 47.2% / 42.4% | 50.1% / 41.9% |

## 5. Same-day cross-sectional ranking

Groups contain events on the same reaction day, with at least two events. Each side holds the top or bottom third, at least one event, with equal weights. Ties split positions fractionally. If all scores on a day are identical, that day has no portfolio. Portfolio events are all events on days where a portfolio was formed. Long and short columns are average SPY-adjusted returns of the selected events before costs.

| Model | Eligible days / events | Portfolio days / events | Rank correlation | Long | Short leg | Gross spread | Net spread |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ridge A | 64 / 187 | 64 / 187 | -0.090 [-0.413, 0.258] | -0.23% | -0.12% | -0.18% | -0.39% [-4.93%, +3.85%] |
| ridge B | 64 / 187 | 64 / 187 | 0.044 [-0.271, 0.349] | +0.19% | -0.55% | +0.49% | +0.29% [-5.55%, +4.79%] |
| ridge C | 64 / 187 | 64 / 187 | -0.184 [-0.552, 0.153] | -0.78% | +1.22% | -1.72% | -1.92% [-7.43%, +2.31%] |
| ridge D | 64 / 187 | 64 / 187 | -0.182 [-0.483, 0.183] | -0.13% | +0.02% | -0.29% | -0.49% [-5.08%, +4.59%] |
| ridge B_no_orders | 64 / 187 | 64 / 187 | 0.071 [-0.256, 0.383] | +0.08% | -0.52% | +0.43% | +0.22% [-5.71%, +4.70%] |
| ridge D_no_orders | 64 / 187 | 64 / 187 | -0.165 [-0.461, 0.194] | -0.06% | +0.02% | -0.22% | -0.42% [-5.08%, +4.66%] |
| ridge AB | 64 / 187 | 64 / 187 | 0.021 [-0.304, 0.371] | +0.37% | -0.95% | +1.12% | +0.91% [-4.10%, +6.05%] |
| ridge AC | 64 / 187 | 64 / 187 | -0.081 [-0.405, 0.263] | +0.07% | +0.26% | +0.02% | -0.19% [-4.63%, +4.08%] |
| ridge BC | 64 / 187 | 64 / 187 | -0.151 [-0.447, 0.172] | -0.46% | +0.07% | -0.26% | -0.47% [-4.61%, +3.96%] |
| bayes A | 64 / 187 | 64 / 187 | -0.090 [-0.413, 0.258] | -0.23% | -0.12% | -0.18% | -0.39% [-4.93%, +3.85%] |
| bayes B | 64 / 187 | 64 / 187 | 0.054 [-0.268, 0.369] | +0.19% | -0.58% | +0.52% | +0.32% [-5.63%, +4.78%] |
| bayes C | 64 / 187 | 64 / 187 | -0.184 [-0.552, 0.153] | -0.78% | +1.22% | -1.72% | -1.92% [-7.43%, +2.31%] |
| bayes D | 64 / 187 | 64 / 187 | -0.112 [-0.419, 0.243] | +0.04% | -0.06% | -0.08% | -0.29% [-4.90%, +4.84%] |
| bayes B_no_orders | 64 / 187 | 64 / 187 | 0.058 [-0.272, 0.379] | +0.06% | -0.52% | +0.40% | +0.20% [-5.74%, +4.70%] |
| bayes D_no_orders | 64 / 187 | 64 / 187 | -0.122 [-0.417, 0.243] | +0.01% | -0.02% | -0.14% | -0.35% [-4.99%, +4.76%] |
| ml A | 64 / 187 | 62 / 183 | -0.098 [-0.433, 0.261] | -0.07% | -0.01% | -0.00% | -0.21% [-4.72%, +4.43%] |
| ml B | 64 / 187 | 64 / 187 | -0.079 [-0.400, 0.294] | -0.38% | -0.02% | -0.56% | -0.77% [-5.09%, +2.76%] |
| ml C | 64 / 187 | 60 / 179 | -0.058 [-0.387, 0.310] | -0.04% | -0.33% | +0.40% | +0.20% [-3.87%, +5.80%] |
| ml D | 64 / 187 | 60 / 178 | -0.177 [-0.498, 0.217] | -0.50% | +0.39% | -0.71% | -0.92% [-5.54%, +4.34%] |
| ml B_no_orders | 64 / 187 | 64 / 187 | -0.079 [-0.400, 0.294] | -0.38% | -0.02% | -0.56% | -0.77% [-5.09%, +2.76%] |
| ml D_no_orders | 64 / 187 | 60 / 178 | -0.177 [-0.498, 0.217] | -0.50% | +0.39% | -0.71% | -0.92% [-5.54%, +4.34%] |
| Original ridge (raw target) | 64 / 187 | 64 / 187 | -0.025 [-0.378, 0.320] | +0.02% | -0.27% | +0.18% | -0.02% [-4.45%, +4.59%] |
| Original bayes (raw target) | 64 / 187 | 64 / 187 | -0.025 [-0.378, 0.320] | +0.02% | -0.27% | +0.18% | -0.02% [-4.45%, +4.59%] |
| Original ml (raw target) | 64 / 187 | 61 / 181 | -0.012 [-0.347, 0.338] | +0.53% | -0.09% | +0.69% | +0.48% [-3.63%, +4.99%] |
| Method A / expanding OLS | 64 / 187 | 64 / 187 | -0.083 [-0.411, 0.265] | -0.23% | -0.12% | -0.19% | -0.39% [-4.93%, +3.85%] |
| Rule strategy | 64 / 187 | 47 / 150 | -0.006 [-0.327, 0.340] | -0.32% | -0.43% | +0.06% | -0.15% [-4.42%, +3.99%] |

The historical base rate is constant within a day, so it cannot rank same-day events.

## 6. Trading performance

These simulations use the existing capital, position sizing, cash limits and transaction costs. Returns are raw portfolio returns. Trade means and medians are net returns per executed trade. Turnover is total entry and exit notional divided by average equity over the full period. SPY beta is estimated from daily portfolio returns. Sector beta is the additional loading on the equal-weighted universe return minus SPY.

**Existing trading rules**

| Model | Trades | Mean trade | Median trade | Cumulative | Sharpe | Max drawdown | Turnover | SPY beta | Sector beta | Avg. net exposure |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ridge A | 265 | +1.14% | +1.18% | +30.1% | 1.53 | -5.7% | 46.0 | 0.07 | 0.09 | +1.5% |
| ridge B | 257 | +0.05% | -0.50% | +1.4% | 0.13 | -10.1% | 51.8 | 0.04 | 0.01 | +2.1% |
| ridge C | 268 | -0.64% | -0.59% | -17.2% | -0.91 | -23.8% | 57.7 | 0.03 | -0.04 | +0.9% |
| ridge D | 269 | +0.23% | +0.54% | +6.1% | 0.38 | -11.6% | 55.0 | -0.01 | 0.04 | -2.0% |
| ridge B_no_orders | 256 | +0.06% | -0.48% | +1.5% | 0.14 | -10.7% | 52.2 | 0.03 | 0.03 | +1.6% |
| ridge D_no_orders | 268 | +0.24% | +0.55% | +6.3% | 0.39 | -11.6% | 54.7 | -0.01 | 0.04 | -1.9% |
| ridge AB | 262 | +1.04% | +1.33% | +27.2% | 1.36 | -9.6% | 48.6 | 0.05 | 0.05 | +0.9% |
| ridge AC | 271 | +0.43% | +0.39% | +11.6% | 0.66 | -10.4% | 51.1 | 0.05 | 0.06 | +0.9% |
| ridge BC | 267 | -0.47% | -0.03% | -12.5% | -0.69 | -21.3% | 53.1 | -0.02 | -0.09 | -0.4% |
| bayes A | 124 | +1.72% | +1.10% | +21.3% | 1.36 | -5.7% | 22.3 | 0.09 | 0.09 | +3.1% |
| bayes B | 93 | +0.75% | -0.50% | +7.0% | 0.71 | -6.2% | 17.5 | 0.03 | 0.00 | +1.2% |
| bayes C | 114 | -0.49% | -0.29% | -5.6% | -0.39 | -12.6% | 22.8 | -0.03 | -0.04 | -0.8% |
| bayes D | 162 | +0.26% | +0.55% | +4.2% | 0.30 | -12.6% | 32.9 | 0.03 | 0.05 | +0.7% |
| bayes B_no_orders | 92 | +0.31% | -0.31% | +2.8% | 0.29 | -6.2% | 17.9 | 0.02 | -0.00 | +1.3% |
| bayes D_no_orders | 159 | +0.32% | +0.68% | +5.0% | 0.35 | -12.0% | 32.1 | 0.03 | 0.05 | +0.8% |
| ml A | 247 | +0.46% | +0.39% | +11.4% | 0.76 | -8.1% | 45.4 | 0.01 | 0.05 | -4.1% |
| ml B | 239 | -0.33% | -0.64% | -7.9% | -0.39 | -19.4% | 51.8 | 0.04 | 0.07 | +1.8% |
| ml C | 257 | -0.12% | +0.39% | -3.1% | -0.14 | -9.6% | 52.5 | 0.04 | 0.05 | +2.4% |
| ml D | 270 | +0.15% | -0.50% | +4.1% | 0.27 | -9.6% | 51.7 | 0.04 | 0.08 | -0.5% |
| ml B_no_orders | 239 | -0.33% | -0.64% | -7.9% | -0.39 | -19.4% | 51.8 | 0.04 | 0.07 | +1.8% |
| ml D_no_orders | 270 | +0.15% | -0.50% | +4.1% | 0.27 | -9.6% | 51.7 | 0.04 | 0.08 | -0.5% |
| Original ridge (raw target) | 264 | +1.13% | +1.14% | +29.8% | 1.46 | -5.8% | 46.2 | 0.13 | 0.14 | +6.6% |
| Original bayes (raw target) | 128 | +1.89% | +1.01% | +24.2% | 1.53 | -4.7% | 22.9 | 0.11 | 0.12 | +5.5% |
| Original ml (raw target) | 255 | +1.02% | +0.67% | +26.0% | 1.63 | -5.2% | 44.0 | 0.07 | 0.07 | +1.3% |
| Method A / expanding OLS | 263 | +1.10% | +1.18% | +29.0% | 1.58 | -5.5% | 45.0 | 0.07 | 0.08 | +2.3% |
| Rule strategy | 219 | +0.15% | +0.32% | +3.3% | 0.27 | -10.8% | 42.6 | -0.03 | -0.01 | -3.0% |
| Historical base rate | 0 | – | – | +0.0% | – | 0.0% | 0.0 | -0.00 | 0.00 | +0.0% |
| Always long | 245 | +0.43% | +0.32% | +10.5% | 0.52 | -9.7% | 45.6 | 0.25 | 0.24 | +21.9% |

**Secondary: trade the forecast sign on every event**

| Model | Trades | Mean trade | Median trade | Cumulative | Sharpe | Max drawdown | Turnover | SPY beta | Sector beta | Avg. net exposure |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ridge A | 273 | +1.10% | +1.18% | +30.1% | 1.54 | -5.7% | 47.5 | 0.06 | 0.09 | +1.2% |
| ridge B | 277 | -0.10% | -0.52% | -2.7% | -0.10 | -11.8% | 57.7 | 0.03 | 0.02 | +1.6% |
| ridge C | 277 | -0.61% | -0.63% | -17.0% | -0.92 | -23.4% | 59.8 | 0.02 | -0.04 | +1.0% |
| ridge D | 277 | +0.29% | +0.54% | +8.2% | 0.47 | -11.6% | 56.0 | -0.01 | 0.05 | -1.8% |
| ridge B_no_orders | 277 | +0.02% | -0.46% | +0.5% | 0.08 | -10.5% | 56.8 | 0.02 | 0.03 | +1.3% |
| ridge D_no_orders | 277 | +0.17% | +0.53% | +4.7% | 0.30 | -11.5% | 57.2 | -0.01 | 0.04 | -2.0% |
| ridge AB | 274 | +0.97% | +1.17% | +26.6% | 1.36 | -8.8% | 50.9 | 0.05 | 0.05 | +0.9% |
| ridge AC | 277 | +0.46% | +0.41% | +12.8% | 0.71 | -10.4% | 52.4 | 0.05 | 0.06 | +1.0% |
| ridge BC | 277 | -0.42% | -0.11% | -11.7% | -0.63 | -21.6% | 54.9 | -0.01 | -0.08 | -0.2% |
| bayes A | 273 | +1.10% | +1.18% | +30.1% | 1.54 | -5.7% | 47.5 | 0.06 | 0.09 | +1.2% |
| bayes B | 277 | +0.12% | -0.11% | +3.3% | 0.24 | -8.6% | 54.9 | 0.02 | 0.01 | +1.5% |
| bayes C | 277 | -0.61% | -0.63% | -17.0% | -0.92 | -23.4% | 59.8 | 0.02 | -0.04 | +1.0% |
| bayes D | 277 | +0.38% | +0.64% | +10.5% | 0.61 | -11.2% | 54.9 | 0.01 | 0.04 | -0.8% |
| bayes B_no_orders | 277 | +0.11% | -0.11% | +3.1% | 0.23 | -9.2% | 55.6 | 0.02 | 0.03 | +1.1% |
| bayes D_no_orders | 277 | +0.39% | +0.64% | +10.8% | 0.62 | -11.3% | 54.8 | 0.00 | 0.04 | -1.1% |
| ml A | 277 | +0.50% | +0.35% | +14.0% | 0.93 | -9.0% | 49.3 | 0.01 | 0.05 | -4.6% |
| ml B | 271 | -0.05% | +0.05% | -1.4% | -0.03 | -17.8% | 57.6 | 0.03 | 0.06 | +1.4% |
| ml C | 276 | -0.12% | +0.33% | -3.4% | -0.14 | -10.1% | 57.6 | 0.05 | 0.06 | +3.0% |
| ml D | 277 | +0.10% | -0.64% | +2.9% | 0.20 | -9.7% | 53.4 | 0.04 | 0.08 | -0.4% |
| ml B_no_orders | 271 | -0.05% | +0.05% | -1.4% | -0.03 | -17.8% | 57.6 | 0.03 | 0.06 | +1.4% |
| ml D_no_orders | 277 | +0.10% | -0.64% | +2.9% | 0.20 | -9.7% | 53.4 | 0.04 | 0.08 | -0.4% |
| Original ridge (raw target) | 273 | +1.04% | +1.03% | +28.4% | 1.39 | -6.6% | 48.1 | 0.14 | 0.14 | +6.4% |
| Original bayes (raw target) | 273 | +1.04% | +1.03% | +28.4% | 1.39 | -6.6% | 48.1 | 0.14 | 0.14 | +6.4% |
| Original ml (raw target) | 273 | +1.03% | +0.72% | +28.2% | 1.72 | -5.5% | 46.5 | 0.06 | 0.07 | +1.1% |
| Method A / expanding OLS | 276 | +1.03% | +1.08% | +28.5% | 1.51 | -6.8% | 47.7 | 0.07 | 0.07 | +2.3% |

The simulator can skip trades because of cash limits or an existing position in the same company. The historical base rate is a probability benchmark and has no trading rule. Directional accuracy, ranking and trading profit are separate outcomes.

**Adjusted trade returns, existing rules.** Each value is the trade direction multiplied by the adjusted stock return, less the stock's round-trip cost.

| Model | Mean raw trade | Mean SPY-adjusted trade | Mean sector-adjusted trade |
| --- | --- | --- | --- |
| ridge A | +1.14% | +0.73% | -0.16% |
| ridge B | +0.05% | +0.01% | +0.19% |
| ridge C | -0.64% | -0.73% | -0.69% |
| ridge D | +0.23% | +0.16% | -0.22% |

## 7. Paired comparisons

The primary family contains four ridge comparisons and three metrics, or 12 tests. The requested 99% intervals retain the previous convention, which corresponds to a Bonferroni correction for five tests. A full Bonferroni correction for 12 tests requires 99.583% intervals, also shown below. Every model and its comparison use identical resamples.

| Comparison | Metric | Difference | 99% interval | 99.583% interval | Verdict |
| --- | --- | --- | --- | --- | --- |
| B minus A | ROC-AUC | -0.090 | [-0.318, 0.154] | [-0.347, 0.192] | inconclusive |
| B minus A | Same-day rank correlation | 0.134 | [-0.500, 0.718] | [-0.608, 0.848] | inconclusive |
| B minus A | Same-day net long-short spread | +0.67% | [-12.48%, +8.57%] | [-15.37%, +9.85%] | inconclusive |
| C minus A | ROC-AUC | -0.119 | [-0.337, 0.145] | [-0.362, 0.169] | inconclusive |
| C minus A | Same-day rank correlation | -0.094 | [-0.825, 0.596] | [-0.891, 0.657] | inconclusive |
| C minus A | Same-day net long-short spread | -1.54% | [-15.19%, +9.83%] | [-18.05%, +11.77%] | inconclusive |
| D minus A | ROC-AUC | -0.063 | [-0.213, 0.103] | [-0.232, 0.121] | inconclusive |
| D minus A | Same-day rank correlation | -0.092 | [-0.574, 0.422] | [-0.617, 0.468] | inconclusive |
| D minus A | Same-day net long-short spread | -0.11% | [-5.49%, +7.71%] | [-6.36%, +9.75%] | inconclusive |
| D minus B | ROC-AUC | 0.027 | [-0.153, 0.212] | [-0.179, 0.240] | inconclusive |
| D minus B | Same-day rank correlation | -0.226 | [-0.675, 0.392] | [-0.746, 0.433] | inconclusive |
| D minus B | Same-day net long-short spread | -0.78% | [-6.45%, +13.38%] | [-7.17%, +15.82%] | inconclusive |

**Sensitivity to the resampling method.** Each cell is a 99% interval for the paired difference.

| Comparison | Metric | Company only | Two-week block only | Quarter only | Two-way product | Two-way inclusion-exclusion |
| --- | --- | --- | --- | --- | --- | --- |
| B − A | ROC-AUC | [-0.228, 0.044] | [-0.234, 0.054] | [-0.247, 0.028] | [-0.318, 0.154] | [-0.236, 0.056] |
| B − A | Same-day rank correlation | [-0.132, 0.421] | [-0.145, 0.407] | [-0.245, 0.430] | [-0.500, 0.718] | [-0.142, 0.409] |
| B − A | Same-day net long-short spread | [-5.02%, +5.22%] | [-4.24%, +4.79%] | [-5.68%, +4.64%] | [-12.48%, +8.57%] | [-4.12%, +5.46%] |
| C − A | ROC-AUC | [-0.255, 0.022] | [-0.251, 0.045] | [-0.276, 0.059] | [-0.337, 0.145] | [-0.272, 0.034] |
| C − A | Same-day rank correlation | [-0.488, 0.282] | [-0.411, 0.267] | [-0.590, 0.296] | [-0.825, 0.596] | [-0.477, 0.289] |
| C − A | Same-day net long-short spread | [-7.42%, +4.52%] | [-7.13%, +4.03%] | [-9.71%, +4.30%] | [-15.19%, +9.83%] | [-6.94%, +3.86%] |
| D − A | ROC-AUC | [-0.150, 0.020] | [-0.147, 0.038] | [-0.151, 0.039] | [-0.213, 0.103] | [-0.157, 0.031] |
| D − A | Same-day rank correlation | [-0.311, 0.210] | [-0.315, 0.164] | [-0.329, 0.100] | [-0.574, 0.422] | [-0.350, 0.166] |
| D − A | Same-day net long-short spread | [-3.42%, +4.02%] | [-2.13%, +3.01%] | [-2.27%, +2.66%] | [-5.49%, +7.71%] | [-3.38%, +3.17%] |
| D − B | ROC-AUC | [-0.072, 0.124] | [-0.081, 0.158] | [-0.064, 0.194] | [-0.153, 0.212] | [-0.089, 0.143] |
| D − B | Same-day rank correlation | [-0.457, 0.061] | [-0.449, 0.009] | [-0.413, 0.055] | [-0.675, 0.392] | [-0.482, 0.030] |
| D − B | Same-day net long-short spread | [-3.83%, +4.72%] | [-3.68%, +4.02%] | [-3.38%, +4.07%] | [-6.45%, +13.38%] | [-4.86%, +3.30%] |

**Secondary and exploratory comparisons.** These do not determine the primary verdict.

| Comparison | Type | ROC-AUC, 95% | Rank correlation, 95% | Net spread, 95% |
| --- | --- | --- | --- | --- |
| ridge B_no_orders − ridge A | exploratory | -0.093 [-0.265, 0.074] | 0.161 [-0.286, 0.585] | +0.61% [-6.88%, +6.20%] |
| ridge B − ridge B_no_orders | exploratory | 0.003 [-0.018, 0.036] | -0.027 [-0.149, 0.075] | +0.06% [-0.66%, +0.97%] |
| ridge D_no_orders − ridge A | exploratory | -0.056 [-0.167, 0.066] | -0.075 [-0.406, 0.311] | -0.03% [-3.85%, +4.96%] |
| ridge D − ridge D_no_orders | exploratory | -0.007 [-0.025, 0.005] | -0.017 [-0.089, 0.010] | -0.07% [-0.43%, +0.08%] |
| ridge AB − ridge A | exploratory | -0.020 [-0.109, 0.083] | 0.111 [-0.202, 0.407] | +1.30% [-1.77%, +5.89%] |
| ridge AC − ridge A | exploratory | -0.036 [-0.131, 0.072] | 0.009 [-0.335, 0.376] | +0.20% [-4.50%, +5.34%] |
| ridge D − ridge AB | exploratory | -0.043 [-0.118, 0.031] | -0.203 [-0.474, 0.063] | -1.41% [-4.51%, +0.96%] |
| ridge BC − ridge B | exploratory | -0.027 [-0.128, 0.075] | -0.195 [-0.529, 0.131] | -0.75% [-7.11%, +7.84%] |
| ridge D − ridge AC | exploratory | -0.027 [-0.110, 0.050] | -0.102 [-0.449, 0.215] | -0.31% [-4.51%, +3.57%] |
| ridge A − Original ridge (raw target) | target correction | 0.014 [-0.027, 0.056] | -0.065 [-0.271, 0.104] | -0.37% [-4.23%, +1.33%] |
| bayes B − bayes A | secondary | -0.089 [-0.264, 0.087] | 0.144 [-0.318, 0.576] | +0.70% [-6.82%, +6.22%] |
| bayes C − bayes A | secondary | -0.119 [-0.290, 0.070] | -0.094 [-0.626, 0.392] | -1.54% [-9.68%, +6.04%] |
| bayes D − bayes A | secondary | -0.063 [-0.180, 0.066] | -0.022 [-0.378, 0.382] | +0.10% [-3.72%, +5.25%] |
| bayes D − bayes B | secondary | 0.025 [-0.108, 0.161] | -0.166 [-0.496, 0.230] | -0.60% [-4.86%, +6.57%] |
| bayes B_no_orders − bayes A | exploratory | -0.091 [-0.265, 0.077] | 0.148 [-0.303, 0.581] | +0.58% [-6.88%, +6.18%] |
| bayes B − bayes B_no_orders | exploratory | 0.003 [-0.019, 0.037] | -0.005 [-0.096, 0.082] | +0.12% [-0.40%, +0.83%] |
| bayes D_no_orders − bayes A | exploratory | -0.058 [-0.169, 0.064] | -0.032 [-0.373, 0.374] | +0.04% [-3.79%, +5.08%] |
| bayes D − bayes D_no_orders | exploratory | -0.005 [-0.023, 0.010] | 0.010 [-0.054, 0.083] | +0.06% [-0.12%, +0.53%] |
| bayes A − Original bayes (raw target) | target correction | 0.015 [-0.026, 0.057] | -0.065 [-0.271, 0.104] | -0.37% [-4.23%, +1.33%] |
| ml B − ml A | secondary | -0.039 [-0.192, 0.120] | 0.019 [-0.502, 0.538] | -0.55% [-7.47%, +4.32%] |
| ml C − ml A | secondary | 0.027 [-0.121, 0.197] | 0.040 [-0.429, 0.516] | +0.74% [-6.62%, +8.82%] |
| ml D − ml A | secondary | -0.021 [-0.112, 0.080] | -0.079 [-0.395, 0.282] | -0.68% [-4.68%, +2.94%] |
| ml D − ml B | secondary | 0.018 [-0.119, 0.145] | -0.098 [-0.561, 0.372] | -0.00% [-4.92%, +6.67%] |
| ml B_no_orders − ml A | exploratory | -0.039 [-0.192, 0.120] | 0.019 [-0.502, 0.538] | -0.55% [-7.47%, +4.32%] |
| ml B − ml B_no_orders | exploratory | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | +0.00% [+0.00%, +0.00%] |
| ml D_no_orders − ml A | exploratory | -0.021 [-0.112, 0.080] | -0.079 [-0.395, 0.282] | -0.68% [-4.68%, +2.94%] |
| ml D − ml D_no_orders | exploratory | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | +0.00% [+0.00%, +0.00%] |
| ml A − Original ml (raw target) | target correction | -0.024 [-0.096, 0.041] | -0.087 [-0.389, 0.194] | -0.43% [-3.08%, +2.25%] |
| Method A / expanding OLS − ridge A | reference | -0.023 [-0.077, 0.026] | 0.007 [-0.059, 0.089] | -0.01% [-0.21%, +0.18%] |
| Rule strategy − ridge A | reference | -0.066 [-0.224, 0.108] | 0.084 [-0.379, 0.559] | -0.30% [-5.95%, +5.34%] |

## 8. Assessment of the bootstrap

The previous two-way bootstrap independently resamples companies and fixed 14-day blocks and multiplies their counts. It preserves dependence within companies and within time blocks, but multiplying two random counts adds substantial noise. An event is dropped whenever either its company or its block is not drawn.

| Method | Mean total weight | Events with zero weight | Max weight | Mean effective events | Mean same-day portfolios lost |
| --- | --- | --- | --- | --- | --- |
| Company only | 278.0 | 36.2% | 7 | 143.1 | 36.0 of 64 |
| Two-week block only | 277.1 | 36.5% | 7 | 143.4 | 23.4 of 64 |
| Quarter only | 276.8 | 34.9% | 6 | 154.0 | 22.3 of 64 |
| Two-way product | 276.6 | 59.5% | 30 | 74.1 | 46.3 of 64 |
| Company-time intersection | 278.0 | 36.7% | 8 | 139.4 | 36.3 of 64 |

| Model | Metric, 95% | Company only | Two-week block only | Quarter only | Two-way product | Two-way inclusion-exclusion |
| --- | --- | --- | --- | --- | --- | --- |
| ridge A | ROC-AUC | [0.537, 0.665] | [0.512, 0.674] | [0.504, 0.673] | [0.471, 0.715] | [0.518, 0.681] |
| ridge D | ROC-AUC | [0.468, 0.605] | [0.449, 0.616] | [0.433, 0.622] | [0.409, 0.661] | [0.454, 0.620] |
| ridge A | Same-day rank correlation | [-0.262, 0.109] | [-0.281, 0.085] | [-0.310, 0.150] | [-0.413, 0.258] | [-0.277, 0.097] |
| ridge D | Same-day rank correlation | [-0.361, 0.067] | [-0.349, -0.026] | [-0.333, -0.013] | [-0.483, 0.183] | [-0.396, 0.031] |
| ridge A | Same-day net long-short spread | [-3.17%, +1.74%] | [-2.89%, +1.83%] | [-2.96%, +2.92%] | [-4.93%, +3.85%] | [-2.82%, +2.04%] |
| ridge D | Same-day net long-short spread | [-3.60%, +2.40%] | [-2.60%, +1.77%] | [-2.28%, +1.82%] | [-5.08%, +4.59%] | [-3.45%, +2.46%] |

- **Company only:** keeps all events of a company together, but ignores shared shocks across companies at the same time.
- **Two-week block only:** keeps contemporaneous events together, but ignores repeated observations of the same company and dependence across block boundaries.
- **Quarter only:** allows longer periods of dependence. There are only ten quarters, two of them very small, so these intervals are unstable.
- **Two-way product:** accounts for both dimensions and is retained for continuity. It tends to be conservative and can shift the bootstrap distribution.
- **Two-way inclusion-exclusion:** combines company and time variances and subtracts their intersection. Following the existing inference code, the variance is never set below either one-way variance. It uses a normal approximation.
- **All main intervals:** reuse fixed forecasts. They omit uncertainty from retraining, feature construction, data revisions and earlier research choices.

**Refitting sensitivity.** The four primary ridge models were refitted in 100 two-way resamples. "Training only" changes the training history and evaluates on the original events. "Training and evaluation" applies the same weights to both. With 100 draws, the 99% tails are very imprecise; this is a supplementary check.

| Comparison | Metric | Mode | Mean difference | Standard deviation | 95% interval |
| --- | --- | --- | --- | --- | --- |
| B minus A | ROC-AUC | training only | -0.054 | 0.052 | [-0.140, 0.042] |
| B minus A | Same-day rank correlation | training only | -0.031 | 0.103 | [-0.217, 0.161] |
| B minus A | Same-day net long-short spread | training only | -0.46% | 1.23% | [-3.11%, +1.92%] |
| C minus A | ROC-AUC | training only | -0.062 | 0.053 | [-0.143, 0.051] |
| C minus A | Same-day rank correlation | training only | -0.112 | 0.101 | [-0.285, 0.108] |
| C minus A | Same-day net long-short spread | training only | -1.53% | 1.31% | [-3.97%, +1.01%] |
| D minus A | ROC-AUC | training only | -0.044 | 0.049 | [-0.129, 0.057] |
| D minus A | Same-day rank correlation | training only | -0.072 | 0.106 | [-0.292, 0.115] |
| D minus A | Same-day net long-short spread | training only | -0.49% | 1.13% | [-2.67%, +1.29%] |
| D minus B | ROC-AUC | training only | 0.010 | 0.033 | [-0.052, 0.074] |
| D minus B | Same-day rank correlation | training only | -0.042 | 0.098 | [-0.214, 0.129] |
| D minus B | Same-day net long-short spread | training only | -0.04% | 1.07% | [-2.07%, +1.90%] |
| B minus A | ROC-AUC | training and evaluation | -0.057 | 0.090 | [-0.197, 0.145] |
| B minus A | Same-day rank correlation | training and evaluation | -0.012 | 0.258 | [-0.512, 0.513] |
| B minus A | Same-day net long-short spread | training and evaluation | -0.36% | 3.17% | [-6.05%, +7.04%] |
| C minus A | ROC-AUC | training and evaluation | -0.064 | 0.094 | [-0.257, 0.116] |
| C minus A | Same-day rank correlation | training and evaluation | -0.116 | 0.288 | [-0.803, 0.469] |
| C minus A | Same-day net long-short spread | training and evaluation | -1.33% | 3.75% | [-9.29%, +6.11%] |
| D minus A | ROC-AUC | training and evaluation | -0.047 | 0.076 | [-0.209, 0.086] |
| D minus A | Same-day rank correlation | training and evaluation | -0.051 | 0.256 | [-0.549, 0.386] |
| D minus A | Same-day net long-short spread | training and evaluation | -0.16% | 2.76% | [-5.82%, +5.69%] |
| D minus B | ROC-AUC | training and evaluation | 0.010 | 0.070 | [-0.117, 0.136] |
| D minus B | Same-day rank correlation | training and evaluation | -0.039 | 0.222 | [-0.610, 0.303] |
| D minus B | Same-day net long-short spread | training and evaluation | +0.19% | 2.50% | [-4.99%, +5.89%] |

## 9. Leakage and robustness audit

| Check | Violations | Checked | Status | Detail |
| --- | --- | --- | --- | --- |
| Primary filing public before decision | 0 | 278 | pass | SEC public time must precede the decision close. |
| Pipeline availability before decision | 0 | 278 | pass | Historical availability is the SEC public time plus an assumed 15 minutes. |
| SEC header agrees with recorded acceptance | 0 | 278 | pass | Acceptance timestamp inside each cached SEC submission. |
| Decision before entry and entry before exit | 0 | 278 | pass | Decision close, next open, scheduled exit close. |
| Training outcomes matured before decision | 0 | 54032 | pass | Counts event-by-training-observation pairs. |
| Training windows overlap the predicted holding window | 0 | 54032 | pass | Training exits must precede the new entry. |
| Entry and exit sessions | 0 | 341 | pass | Checked against the SPY trading calendar. |
| Raw and adjusted target reconstruction | 0 | 341 | pass | Both targets recomputed directly from cached prices. |
| Saved fundamentals match cached primary filings | 0 | 386 | pass | Re-extracted with the existing fundamental extractor. |
| Novelty uses earlier releases only | 0 | 386 | pass | Recomputed in acceptance order from the same issuer's earlier releases. |
| Historical company guidance comparisons | 0 | 772 | pass | Recomputed from earlier releases of the same issuer. |
| Earlier company releases available before decision | 0 | 278 | pass | Every earlier release used for novelty. |
| Linked filings public before decision | 1 | 278 | fail | Later linked filings can affect event identity metadata; model inputs come from the primary filing. |

**Linked-filing exception:** CDNS, event `CIK0000813672:2024-12-31:results`, had a linked filing public at 2025-02-20 11:00:00+00:00, after the decision at 2025-02-19T21:00:00+00:00. The model inputs were taken from the primary filing 0000813672-25-000016, public at 2025-02-18T21:04:08+00:00. The later filing is recorded as event metadata and was not used to construct this event's model inputs.

**Future-data perturbation test.** Prices after each cutoff, filing features of later events, and outcomes not yet matured were changed.

| Cutoff | Forecasts checked | Max feature difference | Max forecast difference | Passed |
| --- | --- | --- | --- | --- |
| 2025-02-19 | 390 | 0.000000 | 0.000000 | True |
| 2025-12-03 | 1014 | 0.000000 | 0.000000 | True |

- Training sets range from 61 to 340 events. Events whose holding periods had not ended before the decision day were excluded from training.
- Standardization, imputation and model fitting use only the current training events. No feature selection was performed.
- Company history enters through earlier releases of the same company and through earlier completed training events. No company identifier is used as a model feature.
- Historical filing availability is reconstructed from SEC timestamps plus an assumed delay. The cache does not prove the exact time each document was disseminated.
- The universe and peer groups are current. Delisted or removed companies are absent, which can bias all models and their differences. The size of this bias cannot be measured with the available data.
- Yahoo prices are adjusted retrospectively. Ratios should be largely unaffected by proportional adjustments, but the data are not a point-in-time price archive.

**Concentration of primary differences.** The two strongest periods are those whose individual removal most reduces the difference. This removal is a stress test; all main results retain every event.

| Comparison | Metric | Full difference | Without two strongest quarters | Quarters removed | Without two strongest weeks | Leave-one-company-out range |
| --- | --- | --- | --- | --- | --- | --- |
| B − A | ROC-AUC | -0.090 | -0.130 | 2024Q4, 2026Q1 | -0.129 | -0.115 to -0.073 |
| B − A | Same-day rank correlation | 0.134 | 0.016 | 2025Q2, 2024Q4 | 0.035 | 0.081 to 0.179 |
| B − A | Same-day net long-short spread | +0.67% | -1.07% | 2024Q4, 2026Q3 | -0.33% | -0.22% to +1.78% |
| C − A | ROC-AUC | -0.119 | -0.172 | 2024Q4, 2025Q4 | -0.162 | -0.146 to -0.105 |
| C − A | Same-day rank correlation | -0.094 | -0.266 | 2025Q4, 2025Q2 | -0.166 | -0.174 to -0.046 |
| C − A | Same-day net long-short spread | -1.54% | -3.80% | 2025Q3, 2025Q2 | -2.93% | -2.93% to -0.46% |
| D − A | ROC-AUC | -0.063 | -0.095 | 2024Q4, 2026Q1 | -0.088 | -0.082 to -0.051 |
| D − A | Same-day rank correlation | -0.092 | -0.180 | 2025Q2, 2025Q3 | -0.162 | -0.121 to -0.056 |
| D − A | Same-day net long-short spread | -0.11% | -1.35% | 2024Q4, 2025Q2 | -1.08% | -0.92% to +0.49% |
| D − B | ROC-AUC | 0.027 | -0.037 | 2026Q2, 2026Q3 | -0.007 | 0.011 to 0.042 |
| D − B | Same-day rank correlation | -0.226 | -0.364 | 2026Q2, 2026Q1 | -0.315 | -0.257 to -0.161 |
| D − B | Same-day net long-short spread | -0.78% | -2.56% | 2026Q2, 2025Q3 | -2.22% | -1.82% to -0.19% |

**Concentration of trading profit, existing rules.**

| Model | Total P&L | Top two companies | Top two weeks | Top two quarters | P&L without top two weeks |
| --- | --- | --- | --- | --- | --- |
| ridge A | $301,089 | $85,416 | $108,059 | $223,811 | $193,030 |
| ridge B | $13,714 | $109,312 | $85,776 | $141,809 | $-72,062 |
| ridge C | $-171,937 | $68,177 | $44,312 | $51,291 | $-216,249 |
| ridge D | $61,439 | $98,403 | $56,100 | $106,040 | $5,339 |

**By quarter.** Company-level results are in `by_company_and_quarter.csv`.

| Quarter | Events | A AUC | B AUC | C AUC | D AUC | A P&L | B P&L | C P&L | D P&L |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2024Q3 | 3 | 0.50 | 1.00 | 1.00 | 0.50 | $15,076 | $-10,646 | $30,008 | $-5,805 |
| 2024Q4 | 35 | 0.38 | 0.57 | 0.58 | 0.57 | $-7,810 | $-13,718 | $-26,531 | $14,035 |
| 2025Q1 | 34 | 0.57 | 0.40 | 0.43 | 0.32 | $56,482 | $-64,459 | $-46,751 | $-71,992 |
| 2025Q2 | 35 | 0.54 | 0.64 | 0.57 | 0.52 | $128,634 | $112,468 | $-28,852 | $17,404 |
| 2025Q3 | 33 | 0.51 | 0.49 | 0.48 | 0.43 | $-19,979 | $-26,009 | $4,965 | $10,029 |
| 2025Q4 | 34 | 0.45 | 0.35 | 0.50 | 0.33 | $-13,626 | $5,093 | $21,283 | $-29,436 |
| 2026Q1 | 34 | 0.55 | 0.54 | 0.42 | 0.49 | $5,174 | $29,341 | $-46,153 | $18,550 |
| 2026Q2 | 35 | 0.79 | 0.32 | 0.27 | 0.72 | $95,177 | $-26,338 | $-87,883 | $87,490 |
| 2026Q3 | 34 | 0.69 | 0.54 | 0.46 | 0.62 | $49,134 | $1,003 | $997 | $14,186 |
| 2026Q4 | 1 | – | – | – | – | $-7,172 | $6,979 | $6,979 | $6,979 |

## 10. Verification

| Check | Maximum difference | Passed |
| --- | --- | --- |
| original_ridge versus previous diagnostic f_regression | 7.22e-16 | True |
| original_bayes versus previous diagnostic f_bayes | 5.55e-16 | True |
| original_ml versus previous diagnostic f_ml | 9.89e-17 | True |
| ridge_A versus previous diagnostic f_regression_abn | 9.99e-16 | True |
| bayes_A versus previous diagnostic f_bayes_abn | 1.25e-15 | True |
| ml_A versus previous diagnostic f_ml_abn | 9.87e-17 | True |
| method_a versus previous diagnostic f_method_a | 9.89e-17 | True |
| rule versus previous diagnostic f_rule | 0 | True |
| Trading sides versus existing strategy functions (12 events) | 0 | True |
| Separate simulator versus eventkit.sim.simulate | 0 | True |
| Weighted ridge with unit weights versus primary ridge | 0 | True |

Existing files checked: 701. Changed, added or removed: 0.

## 11. Limitations and unresolved issues

- The evaluation period is not a fresh holdout. Events after 2026-09-30 were not used.
- C is a limited set of existing qualitative proxies. This test cannot determine the value of a comprehensive qualitative analysis of filings.
- Several fundamental fields are sparse, especially orders. Backlog and analyst-consensus surprises are unavailable across the full sample.
- B and C are standalone filing models. Their comparison with A does not directly measure the gain from adding one filing source to A; the exploratory A + B and A + C models address that question.
- D − B adds both market information and qualitative proxies to B, so it does not isolate qualitative information.
- Borrowing costs, hedge costs and market impact beyond the existing cost estimate are excluded.
- The sample is small, and many related models have been examined on it over time.

## 12. Final verdict

This analysis does not establish that filing-derived information adds predictive value beyond price, volume and timing. The primary results are inconclusive.
