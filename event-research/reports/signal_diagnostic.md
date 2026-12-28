# Signal diagnostic: direction and ranking

**Conclusion: this sample shows evidence of neither directional prediction nor cross-sectional ranking.** The sample is small, so this does not prove there is no ability.

- **Direction: none.** The regression's ROC-AUC is 0.586 [0.456, 0.701], where 0.5 is chance. The price/volume-only baseline scores 0.619, so the existing models add nothing to it. The regression's interval depends on the method: resampling companies alone puts it just above chance.
- **Ranking: none.** The regression's rank correlation is 0.026 [-0.203, 0.302] within a week and -0.025 [-0.378, 0.320] within a day.
- **Long-short spread.** It is +3.45% [-1.78%, +9.42%] after costs in same-week groups. Without its two best weeks it is +1.62%, and in same-day groups it is about zero.
- **Market exposure.** Trading the regression's sign on every event nets +1.16% raw, +0.72% SPY-adjusted and -0.13% sector-adjusted.
- **Own history.** Removing the company's own past events changes almost nothing.

**Status: exploratory.** These events were already examined in earlier work, so nothing here is confirmatory. Events after 2026-09-30 are not in the dataset and were not looked at. They are the first possible confirmatory sample.

The company list is today's, so firms that were dropped or delisted are missing.

## Sample and method

- 278 events, 34 companies, decided 2024-09-06 to 2026-10-01. Every model is scored on all of them.
- 45.3% had a positive SPY-adjusted return. Mean +0.12%, median -0.38%.
- Same-week groups: 223 events in 31 weeks. Same-day groups: 187 events on 64 days.
- Entry is the next open, exit is the fifth close after it, and cost is the existing round-trip estimate. Stock borrow and the SPY or sector hedge are not charged.
- Each forecast is refitted on events whose holding period ended before the decision day.
- Brackets are 95% intervals from 4,000 resamples of companies and two-week blocks together. This method leans wide.
- The forecasts reproduce the saved comparison: yes.
- Look-ahead test: all prices after three cut-off dates were scrambled and 417 forecasts recomputed. None changed.
- Inputs: `out/events.json` 4080c7edfa3b, `cache/prices.csv` 6781a8c36add.

**Models.** The regression, Bayes and ML models forecast the raw return. They are scored as they are, against the SPY-adjusted outcome. The rows marked "SPY-adjusted target" use the same code and settings with the training outcome swapped, as a secondary check. "Ridge plus event facts" is the existing validation model with revenue, margin, guidance and novelty fields.

**Baselines.** The existing models already use only price, volume and days since the last event. So "Price/volume ridge" is close to the regression itself. It drops the days-since-last-event field and is trained on the SPY-adjusted return. "Reaction continues" predicts the sign of the first-day move and fits nothing.

**Overlap between models.** Rank correlation of forecasts: regression and Bayes 1.00, regression and Method A 0.82, regression and ML 0.42. They are not independent tests.

## 1. Direction

| Model | Predicts up | Accuracy | Balanced accuracy | Precision (up) | Recall (up) | ROC-AUC |
| --- | --- | --- | --- | --- | --- | --- |
| Regression (ridge) | 64% | 55.8% [44.6%, 66.2%] | 57.1% [46.6%, 67.0%] | 50.8% | 71.4% | 0.586 [0.456, 0.701] |
| Bayes | 64% | 55.8% [44.6%, 66.2%] | 57.1% [46.6%, 67.0%] | 50.8% | 71.4% | 0.585 [0.455, 0.701] |
| ML (boosting) | 53% | 52.5% [42.3%, 62.2%] | 52.8% [42.7%, 62.6%] | 47.9% | 55.6% | 0.506 [0.392, 0.622] |
| Rule | 37% | 54.7% [44.1%, 65.5%] | 53.5% [43.0%, 64.2%] | 50.0% | 40.5% | 0.534 [0.418, 0.653] |
| Method A (OLS) | 55% | 56.1% [46.0%, 65.9%] | 56.6% [46.5%, 65.9%] | 51.3% | 61.9% | 0.577 [0.452, 0.699] |
| Always positive | 100% | 45.3% [34.9%, 56.0%] | 50.0% [50.0%, 50.0%] | 45.3% | 100.0% | 0.500 [0.500, 0.500] |
| Historical base rate | 21% | 50.0% [40.0%, 60.9%] | 47.3% [39.1%, 56.1%] | 39.0% | 18.3% | 0.444 [0.331, 0.584] |
| Price/volume ridge | 58% | 59.0% [48.7%, 68.0%] | 59.8% [49.6%, 68.4%] | 53.8% | 68.3% | 0.619 [0.499, 0.724] |
| Reaction continues | 41% | 54.3% [43.4%, 65.2%] | 53.5% [42.9%, 64.5%] | 49.6% | 45.2% | 0.518 [0.395, 0.640] |
| Regression, SPY-adjusted target | 54% | 57.9% [47.1%, 67.9%] | 58.3% [47.3%, 68.0%] | 53.0% | 62.7% | 0.600 [0.471, 0.715] |
| Bayes, SPY-adjusted target | 54% | 57.9% [47.1%, 67.9%] | 58.3% [47.3%, 68.0%] | 53.0% | 62.7% | 0.600 [0.471, 0.715] |
| ML, SPY-adjusted target | 40% | 50.7% [41.1%, 59.9%] | 49.8% [40.3%, 58.8%] | 45.0% | 39.7% | 0.482 [0.373, 0.588] |
| Ridge plus event facts | 51% | 53.2% [42.6%, 63.9%] | 53.4% [43.0%, 63.9%] | 48.6% | 54.8% | 0.558 [0.432, 0.683] |

The rule takes no side on many events. There it uses the base-rate class for accuracy and a tied score for AUC.

Existing models minus each baseline, on the same resamples:

| Model | Accuracy vs always positive | Accuracy vs base rate | Accuracy vs price/volume | AUC vs price/volume |
| --- | --- | --- | --- | --- |
| Regression (ridge) | +10.43% [-2.03%, +23.31%] | +5.76% [-11.68%, +21.07%] | -3.24% [-10.44%, +4.07%] | -0.033 [-0.097, 0.032] |
| Bayes | +10.43% [-2.03%, +23.31%] | +5.76% [-11.68%, +21.07%] | -3.24% [-10.44%, +4.07%] | -0.033 [-0.097, 0.030] |
| ML (boosting) | +7.19% [-7.34%, +20.86%] | +2.52% [-13.29%, +17.27%] | -6.47% [-18.93%, +6.51%] | -0.112 [-0.243, 0.033] |
| Rule | +9.35% [-7.48%, +26.10%] | +4.68% [-7.33%, +16.30%] | -4.32% [-18.90%, +11.54%] | -0.084 [-0.233, 0.087] |
| Method A (OLS) | +10.79% [-2.71%, +23.77%] | +6.12% [-9.39%, +20.28%] | -2.88% [-11.36%, +5.46%] | -0.041 [-0.117, 0.032] |

## 2. Cross-sectional ranking

Spearman correlation of forecast and outcome, ranked inside each group:

| Model | Same week | Same day | All events pooled |
| --- | --- | --- | --- |
| Regression (ridge) | 0.026 [-0.203, 0.302] | -0.025 [-0.378, 0.320] | 0.156 |
| Bayes | 0.029 [-0.199, 0.305] | -0.025 [-0.378, 0.320] | 0.155 |
| ML (boosting) | 0.018 [-0.216, 0.273] | -0.012 [-0.347, 0.338] | 0.036 |
| Rule | 0.025 [-0.255, 0.298] | -0.006 [-0.327, 0.340] | 0.032 |
| Method A (OLS) | 0.038 [-0.220, 0.317] | -0.083 [-0.411, 0.265] | 0.127 |
| Price/volume ridge | 0.086 [-0.145, 0.337] | -0.050 [-0.393, 0.309] | 0.183 |
| Reaction continues | 0.096 [-0.193, 0.366] | 0.084 [-0.239, 0.421] | -0.012 |
| Regression, SPY-adjusted target | 0.058 [-0.188, 0.327] | -0.090 [-0.413, 0.258] | 0.164 |
| Bayes, SPY-adjusted target | 0.061 [-0.187, 0.329] | -0.090 [-0.413, 0.258] | 0.164 |
| ML, SPY-adjusted target | -0.001 [-0.252, 0.244] | -0.098 [-0.433, 0.261] | 0.001 |
| Ridge plus event facts | 0.049 [-0.208, 0.293] | 0.005 [-0.326, 0.339] | 0.117 |

The pooled column compares events months apart. It is shown for contrast and is not evidence of ranking.

Top third minus bottom third, SPY-adjusted:

| Model | Top third | Bottom third | Spread before cost | Net spread, same week | Net spread, same day |
| --- | --- | --- | --- | --- | --- |
| Regression (ridge) | +2.22% | -0.17% | +3.65% | +3.45% [-1.78%, +9.42%] | -0.02% [-4.45%, +4.59%] |
| Bayes | +2.22% | -0.17% | +3.65% | +3.45% [-1.78%, +9.42%] | -0.02% [-4.45%, +4.59%] |
| ML (boosting) | +1.99% | +0.34% | +3.65% | +3.45% [-2.56%, +9.72%] | +0.48% [-3.63%, +4.99%] |
| Rule | +1.09% | -0.00% | +2.07% | +1.87% [-2.57%, +7.40%] | -0.15% [-4.42%, +3.99%] |
| Method A (OLS) | +2.02% | -0.40% | +3.42% | +3.22% [-2.14%, +9.53%] | -0.39% [-4.93%, +3.85%] |
| Price/volume ridge | +2.04% | -0.75% | +4.01% | +3.81% [-1.58%, +9.04%] | +0.08% [-4.97%, +4.73%] |
| Reaction continues | +1.43% | +0.06% | +1.82% | +1.62% [-4.14%, +7.06%] | +0.27% [-4.39%, +4.08%] |
| Regression, SPY-adjusted target | +1.86% | -0.53% | +3.27% | +3.07% [-2.16%, +9.12%] | -0.39% [-4.93%, +3.85%] |
| Bayes, SPY-adjusted target | +1.86% | -0.53% | +3.27% | +3.07% [-2.16%, +9.12%] | -0.39% [-4.93%, +3.85%] |
| ML, SPY-adjusted target | +1.84% | +0.81% | +2.59% | +2.39% [-3.02%, +8.87%] | -0.21% [-4.72%, +4.43%] |
| Ridge plus event facts | +1.96% | -0.23% | +2.06% | +1.86% [-3.27%, +8.11%] | +0.65% [-3.85%, +5.18%] |

The leg columns average over events and the spread averages over weeks, so they do not subtract exactly. A same-week portfolio could not be traded exactly as shown, because the week's full list is known only at its end. The same-day version could.

## 3. Own history or other companies

"Others only" removes the company's own past events from training:

| Model | AUC, existing | AUC, others only | Gain from own history | Rank corr., existing | Rank corr., others only | Gain from own history |
| --- | --- | --- | --- | --- | --- | --- |
| Regression (ridge) | 0.586 | 0.588 [0.457, 0.702] | -0.003 [-0.039, 0.031] | 0.026 | 0.023 [-0.224, 0.292] | 0.002 [-0.113, 0.133] |
| Bayes | 0.585 | 0.588 [0.456, 0.701] | -0.003 [-0.039, 0.031] | 0.029 | 0.021 [-0.226, 0.293] | 0.008 [-0.109, 0.141] |
| ML (boosting) | 0.506 | 0.492 [0.380, 0.607] | 0.014 [-0.030, 0.062] | 0.018 | -0.013 [-0.255, 0.236] | 0.031 [-0.093, 0.176] |
| Method A (OLS) | 0.577 | 0.582 [0.455, 0.703] | -0.005 [-0.045, 0.026] | 0.038 | 0.050 [-0.202, 0.308] | -0.012 [-0.135, 0.112] |
| Price/volume ridge | 0.619 | 0.620 [0.496, 0.727] | -0.002 [-0.042, 0.039] | 0.086 | 0.057 [-0.175, 0.295] | 0.029 [-0.090, 0.153] |
| Ridge plus event facts | 0.558 | 0.549 [0.420, 0.671] | 0.009 [-0.026, 0.051] | 0.049 | 0.071 [-0.194, 0.313] | -0.021 [-0.157, 0.098] |

### By quarter

| Quarter | Events | Up | Regr. AUC (others only) | Bayes AUC (others only) | ML AUC (others only) | Meth. A AUC (others only) | Regr. rank corr. | Bayes rank corr. | ML rank corr. | Meth. A rank corr. |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2024Q3 | 3 | 67% | 0.50 (0.50) | 0.50 (0.50) | 1.00 (1.00) | 1.00 (1.00) | – | – | – | – |
| 2024Q4 | 35 | 29% | 0.38 (0.37) | 0.38 (0.37) | 0.60 (0.56) | 0.38 (0.42) | -0.45 | -0.42 | -0.01 | -0.47 |
| 2025Q1 | 34 | 50% | 0.52 (0.50) | 0.52 (0.50) | 0.40 (0.43) | 0.58 (0.51) | 0.09 | 0.09 | -0.11 | 0.25 |
| 2025Q2 | 35 | 74% | 0.48 (0.53) | 0.48 (0.53) | 0.44 (0.41) | 0.54 (0.60) | -0.12 | -0.12 | -0.10 | -0.04 |
| 2025Q3 | 33 | 48% | 0.59 (0.54) | 0.59 (0.55) | 0.52 (0.50) | 0.52 (0.51) | -0.06 | -0.06 | -0.02 | -0.20 |
| 2025Q4 | 34 | 29% | 0.46 (0.45) | 0.46 (0.45) | 0.50 (0.53) | 0.46 (0.47) | -0.28 | -0.28 | -0.05 | -0.13 |
| 2026Q1 | 34 | 50% | 0.55 (0.56) | 0.55 (0.56) | 0.58 (0.58) | 0.54 (0.58) | 0.25 | 0.25 | 0.25 | 0.08 |
| 2026Q2 | 35 | 34% | 0.79 (0.81) | 0.79 (0.81) | 0.62 (0.57) | 0.79 (0.79) | 0.58 | 0.58 | 0.44 | 0.60 |
| 2026Q3 | 34 | 47% | 0.64 (0.64) | 0.64 (0.64) | 0.41 (0.45) | 0.58 (0.60) | 0.16 | 0.16 | -0.24 | 0.17 |
| 2026Q4 | 1 | 0% | – (–) | – (–) | – (–) | – (–) | – | – | – | – |

### By company

Accuracy, with others-only training in brackets. About eight events each, so single rows mean little.

| Company | Events | Up | Regr. | Bayes | ML | Meth. A | Regr. net per event |
| --- | --- | --- | --- | --- | --- | --- | --- |
| AMAT | 8 | 62% | 50% (50%) | 50% (50%) | 38% (38%) | 50% (50%) | +0.19% |
| AMD | 8 | 75% | 50% (50%) | 50% (50%) | 62% (62%) | 62% (50%) | +2.18% |
| AMZN | 8 | 50% | 62% (62%) | 62% (62%) | 38% (50%) | 75% (88%) | -0.47% |
| ANET | 8 | 25% | 38% (50%) | 38% (50%) | 62% (62%) | 38% (38%) | -1.41% |
| AVGO | 9 | 56% | 67% (67%) | 67% (67%) | 56% (56%) | 56% (56%) | +1.90% |
| BA | 9 | 44% | 67% (67%) | 67% (67%) | 67% (56%) | 44% (44%) | +2.04% |
| CDNS | 8 | 38% | 62% (62%) | 62% (62%) | 75% (62%) | 75% (75%) | +0.68% |
| CW | 5 | 40% | 60% (60%) | 60% (60%) | 80% (60%) | 80% (60%) | +0.38% |
| GD | 8 | 25% | 62% (62%) | 62% (62%) | 50% (50%) | 50% (50%) | +0.59% |
| GE | 8 | 62% | 75% (75%) | 75% (75%) | 50% (50%) | 75% (75%) | +0.21% |
| GOOGL | 8 | 62% | 50% (50%) | 50% (50%) | 62% (75%) | 25% (25%) | +0.34% |
| HEI | 8 | 25% | 62% (62%) | 62% (62%) | 50% (50%) | 75% (62%) | +1.39% |
| HII | 8 | 50% | 62% (62%) | 62% (62%) | 50% (62%) | 62% (62%) | +0.80% |
| HWM | 8 | 62% | 88% (88%) | 88% (88%) | 50% (25%) | 62% (62%) | +1.78% |
| INTC | 8 | 62% | 38% (38%) | 38% (38%) | 62% (62%) | 50% (50%) | +1.10% |
| KLAC | 8 | 50% | 75% (62%) | 75% (62%) | 50% (38%) | 88% (88%) | +1.20% |
| LHX | 8 | 38% | 50% (50%) | 50% (50%) | 38% (50%) | 50% (50%) | +0.22% |
| LMT | 8 | 38% | 50% (50%) | 50% (50%) | 62% (62%) | 25% (38%) | -0.01% |
| LRCX | 8 | 50% | 38% (38%) | 38% (38%) | 38% (50%) | 50% (50%) | -1.52% |
| META | 8 | 38% | 50% (50%) | 50% (50%) | 38% (38%) | 50% (50%) | -0.95% |
| MPWR | 8 | 25% | 62% (62%) | 62% (62%) | 50% (50%) | 62% (62%) | +1.01% |
| MRVL | 9 | 67% | 67% (67%) | 67% (67%) | 89% (89%) | 67% (78%) | +5.15% |
| MSFT | 8 | 25% | 62% (62%) | 62% (62%) | 25% (12%) | 75% (75%) | +0.88% |
| MU | 9 | 22% | 22% (22%) | 22% (22%) | 44% (33%) | 22% (22%) | -3.63% |
| NOC | 8 | 50% | 88% (88%) | 88% (88%) | 62% (62%) | 62% (62%) | +2.84% |
| NVDA | 8 | 25% | 38% (38%) | 38% (38%) | 25% (25%) | 50% (50%) | -1.26% |
| ON | 8 | 75% | 38% (38%) | 38% (38%) | 62% (38%) | 50% (50%) | -0.34% |
| ORCL | 9 | 44% | 44% (44%) | 44% (44%) | 22% (22%) | 67% (67%) | -1.57% |
| QCOM | 8 | 75% | 62% (75%) | 62% (75%) | 50% (50%) | 75% (75%) | +2.63% |
| RTX | 8 | 50% | 88% (75%) | 88% (75%) | 62% (62%) | 75% (75%) | +1.89% |
| SMCI | 11 | 27% | 45% (55%) | 45% (55%) | 64% (64%) | 36% (55%) | +6.22% |
| SNPS | 8 | 38% | 12% (12%) | 12% (12%) | 62% (50%) | 50% (38%) | -4.56% |
| TDG | 9 | 33% | 56% (56%) | 56% (56%) | 33% (56%) | 56% (56%) | +0.48% |
| TXT | 8 | 38% | 62% (75%) | 62% (75%) | 62% (62%) | 38% (38%) | +2.00% |

## 4. Market exposure

Net return per event, trading the forecast's sign on every event. Average side runs from -1 (all short) to +1 (all long).

| Model | Average side | Raw | SPY-adjusted | Sector-adjusted |
| --- | --- | --- | --- | --- |
| Always positive | +1.00 | +0.72% [-0.85%, +2.43%] | +0.02% [-1.27%, +1.54%] | -0.28% [-1.44%, +0.98%] |
| Regression (ridge) | +0.27 | +1.16% [-0.40%, +2.84%] | +0.72% [-0.72%, +2.31%] | -0.13% [-1.35%, +1.19%] |
| Bayes | +0.27 | +1.16% [-0.40%, +2.84%] | +0.72% [-0.72%, +2.31%] | -0.13% [-1.35%, +1.19%] |
| ML (boosting) | +0.05 | +1.08% [-0.36%, +2.91%] | +0.64% [-0.66%, +2.28%] | +0.15% [-1.12%, +1.72%] |
| Rule | -0.27 | -0.09% [-1.68%, +1.59%] | +0.17% [-1.25%, +1.69%] | +0.32% [-0.88%, +1.78%] |
| Method A (OLS) | +0.09 | +1.19% [-0.31%, +2.90%] | +0.67% [-0.74%, +2.13%] | -0.07% [-1.19%, +1.25%] |
| Price/volume ridge | +0.15 | +1.10% [-0.34%, +2.47%] | +0.71% [-0.67%, +2.07%] | -0.21% [-1.44%, +1.08%] |
| Reaction continues | -0.17 | -0.21% [-1.77%, +1.35%] | -0.07% [-1.49%, +1.35%] | +0.01% [-1.25%, +1.41%] |

Net return per signal, using each strategy's own existing trade rule. The strategies pick different events here:

| Strategy | Signals | Average side | Raw | SPY-adjusted | Sector-adjusted |
| --- | --- | --- | --- | --- | --- |
| Rule | 219 | -0.15 | +0.15% [-1.54%, +2.05%] | +0.21% [-1.37%, +1.99%] | +0.18% [-1.24%, +1.83%] |
| Regression (ridge) | 269 | +0.30 | +1.30% [-0.33%, +3.06%] | +0.84% [-0.63%, +2.51%] | -0.03% [-1.24%, +1.35%] |
| Bayes | 130 | +0.51 | +2.22% [-0.41%, +5.14%] | +1.37% [-1.08%, +4.17%] | +0.01% [-2.04%, +2.41%] |
| ML (boosting) | 258 | +0.05 | +0.97% [-0.42%, +2.59%] | +0.56% [-0.71%, +2.10%] | +0.15% [-1.14%, +1.64%] |

Same-week net spread:

| Model | Raw | SPY-adjusted | Sector-adjusted |
| --- | --- | --- | --- |
| Regression (ridge) | +3.48% [-1.85%, +9.50%] | +3.45% [-1.78%, +9.42%] | +2.15% [-2.73%, +8.16%] |
| Bayes | +3.48% [-1.85%, +9.50%] | +3.45% [-1.78%, +9.42%] | +2.15% [-2.73%, +8.16%] |
| ML (boosting) | +3.56% [-2.37%, +10.08%] | +3.45% [-2.56%, +9.72%] | +3.24% [-2.10%, +9.20%] |
| Rule | +1.78% [-2.68%, +7.54%] | +1.87% [-2.57%, +7.40%] | +2.13% [-2.25%, +7.30%] |
| Method A (OLS) | +3.14% [-2.10%, +9.55%] | +3.22% [-2.14%, +9.53%] | +1.74% [-3.22%, +7.94%] |
| Price/volume ridge | +3.66% [-1.64%, +8.86%] | +3.81% [-1.58%, +9.04%] | +2.29% [-2.96%, +7.51%] |

## 5. Concentration

The two best quarters are picked after the fact for each row, so removing them pushes every result down. That is a stress test, not a fair estimate.

| Model | Measure | Full sample | Without two best quarters | Quarters removed | Lowest, one company out | Highest, one company out |
| --- | --- | --- | --- | --- | --- | --- |
| Regression (ridge) | ROC-AUC | 0.586 | 0.543 [0.396, 0.674] | 2026Q2, 2026Q3 | 0.575 (without MRVL) | 0.600 (without MU) |
| Regression (ridge) | Same-week rank correlation | 0.026 | -0.106 [-0.353, 0.185] | 2026Q1, 2026Q2 | -0.022 (without MRVL) | 0.053 (without LMT) |
| Regression (ridge) | Same-week net spread | +3.45% | +0.78% [-4.06%, +5.14%] | 2025Q1, 2026Q2 | +1.11% (without MRVL) | +4.39% (without ON) |
| Bayes | ROC-AUC | 0.585 | 0.543 [0.396, 0.673] | 2026Q2, 2026Q3 | 0.575 (without MRVL) | 0.600 (without MU) |
| Bayes | Same-week rank correlation | 0.029 | -0.102 [-0.346, 0.188] | 2026Q1, 2026Q2 | -0.019 (without MRVL) | 0.057 (without LMT) |
| Bayes | Same-week net spread | +3.45% | +0.78% [-4.06%, +5.14%] | 2025Q1, 2026Q2 | +1.11% (without MRVL) | +4.39% (without ON) |
| ML (boosting) | ROC-AUC | 0.506 | 0.478 [0.348, 0.613] | 2024Q4, 2026Q2 | 0.490 (without MRVL) | 0.517 (without ORCL) |
| ML (boosting) | Same-week rank correlation | 0.018 | -0.092 [-0.347, 0.189] | 2026Q1, 2026Q2 | -0.013 (without MRVL) | 0.058 (without NVDA) |
| ML (boosting) | Same-week net spread | +3.45% | +0.63% [-4.58%, +4.63%] | 2025Q1, 2026Q2 | +1.82% (without SMCI) | +4.60% (without NVDA) |
| Rule | ROC-AUC | 0.534 | 0.496 [0.363, 0.629] | 2025Q1, 2025Q4 | 0.525 (without MSFT) | 0.547 (without GD) |
| Rule | Same-week rank correlation | 0.025 | -0.075 [-0.390, 0.227] | 2025Q1, 2025Q4 | -0.009 (without BA) | 0.056 (without TXT) |
| Rule | Same-week net spread | +1.87% | -0.83% [-4.64%, +3.27%] | 2025Q1, 2026Q2 | -0.07% (without SMCI) | +2.44% (without ON) |
| Method A (OLS) | ROC-AUC | 0.577 | 0.552 [0.407, 0.685] | 2026Q2, 2026Q3 | 0.564 (without KLAC) | 0.590 (without MU) |
| Method A (OLS) | Same-week rank correlation | 0.038 | -0.091 [-0.358, 0.203] | 2025Q1, 2026Q2 | -0.004 (without MRVL) | 0.064 (without HII) |
| Method A (OLS) | Same-week net spread | +3.22% | +0.41% [-4.43%, +6.13%] | 2025Q1, 2026Q2 | +1.31% (without MRVL) | +3.93% (without ON) |

## Verdict by the fixed rules

Intervals here are widened to 99% because 5 models were tested.

| Model | Direction | AUC | Ranking | Same-week rank correlation |
| --- | --- | --- | --- | --- |
| Regression (ridge) | none | 0.586 [0.416, 0.737] | none | 0.026 [-0.292, 0.394] |
| Bayes | none | 0.585 [0.415, 0.737] | none | 0.029 [-0.285, 0.394] |
| ML (boosting) | none | 0.506 [0.345, 0.653] | none | 0.018 [-0.304, 0.364] |
| Rule | none | 0.534 [0.380, 0.693] | none | 0.025 [-0.341, 0.395] |
| Method A (OLS) | none | 0.577 [0.412, 0.732] | none | 0.038 [-0.305, 0.395] |

**Power.** With this sample, an AUC of about 0.67 or a same-week rank correlation of about 0.36 would be needed for an 80% chance of detection. Smaller real effects would usually be missed.

## Added after the first run

These two tables were not planned and do not affect the verdict.

**Interval method.** The planned method is the widest. The others ignore one source of dependence.

| Model | Resampled by | ROC-AUC | Same-week rank correlation | Same-week net spread |
| --- | --- | --- | --- | --- |
| Regression (ridge) | Company only | 0.586 [0.521, 0.650] | 0.026 [-0.100, 0.152] | +3.45% [-0.32%, +6.35%] |
| Regression (ridge) | Two-week block only | 0.586 [0.499, 0.664] | 0.026 [-0.120, 0.209] | +3.45% [+0.15%, +7.47%] |
| Regression (ridge) | Quarter only | 0.586 [0.503, 0.657] | 0.026 [-0.180, 0.248] | +3.45% [-0.63%, +7.95%] |
| Regression (ridge) | Company and block (used here) | 0.586 [0.456, 0.701] | 0.026 [-0.203, 0.302] | +3.45% [-1.78%, +9.42%] |
| ML (boosting) | Company only | 0.506 [0.448, 0.561] | 0.018 [-0.127, 0.152] | +3.45% [-0.96%, +5.96%] |
| ML (boosting) | Two-week block only | 0.506 [0.435, 0.590] | 0.018 [-0.108, 0.178] | +3.45% [-0.11%, +8.08%] |
| ML (boosting) | Quarter only | 0.506 [0.452, 0.583] | 0.018 [-0.112, 0.183] | +3.45% [-0.29%, +7.85%] |
| ML (boosting) | Company and block (used here) | 0.506 [0.392, 0.622] | 0.018 [-0.216, 0.273] | +3.45% [-2.56%, +9.72%] |
| Method A (OLS) | Company only | 0.577 [0.517, 0.638] | 0.038 [-0.102, 0.178] | +3.22% [-0.54%, +6.43%] |
| Method A (OLS) | Two-week block only | 0.577 [0.485, 0.659] | 0.038 [-0.140, 0.227] | +3.22% [-0.21%, +7.32%] |
| Method A (OLS) | Quarter only | 0.577 [0.488, 0.652] | 0.038 [-0.173, 0.258] | +3.22% [-0.88%, +7.58%] |
| Method A (OLS) | Company and block (used here) | 0.577 [0.452, 0.699] | 0.038 [-0.220, 0.317] | +3.22% [-2.14%, +9.53%] |
| Price/volume ridge | Company only | 0.619 [0.555, 0.682] | 0.086 [-0.043, 0.200] | +3.81% [-0.00%, +5.89%] |
| Price/volume ridge | Two-week block only | 0.619 [0.538, 0.681] | 0.086 [-0.053, 0.242] | +3.81% [+0.80%, +7.68%] |
| Price/volume ridge | Quarter only | 0.619 [0.535, 0.680] | 0.086 [-0.090, 0.278] | +3.81% [+0.01%, +8.19%] |
| Price/volume ridge | Company and block (used here) | 0.619 [0.499, 0.724] | 0.086 [-0.145, 0.337] | +3.81% [-1.58%, +9.04%] |

**Weeks behind the spread.** The two best weeks are picked after the fact.

| Model | Mean net spread | Median week | Weeks above zero | Two best weeks | Mean without them |
| --- | --- | --- | --- | --- | --- |
| Regression (ridge) | +3.45% | +1.17% | 61% | 2026-W22 (+31.97%), 2025-W07 (+27.80%) | +1.62% |
| ML (boosting) | +3.45% | -0.60% | 42% | 2025-W07 (+44.98%), 2026-W22 (+31.97%) | +1.03% |
| Method A (OLS) | +3.22% | +1.17% | 52% | 2026-W22 (+31.97%), 2025-W07 (+27.80%) | +1.38% |
| Price/volume ridge | +3.81% | +1.17% | 58% | 2026-W22 (+31.97%), 2025-W07 (+27.80%) | +2.01% |
