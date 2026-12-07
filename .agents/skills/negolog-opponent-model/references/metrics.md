# Opponent model metrics and loggers

All metrics compare the **estimated** preference with the opponent's **real** preference over **all bids** of the
domain (`u` = real utility, `û` = estimated utility, vectorized via `BidSpace.vectorized_utilities`). Source:
`AbstractOpponentModel.calculate_error` (`nenv/OpponentModel.py`), after Baarslag et al. (2013) and Keskin et al.
(2023).

## Accuracy metrics (`model.calculate_error(real_preference)`)

| Metric | Definition | Range / better | What it tells |
| --- | --- | --- | --- |
| RMSE | `sqrt(mean((u - û)^2))` | [0, 1], lower | Magnitude error of the utilities |
| Pearson | Linear correlation of `u` and `û` | [-1, 1], higher | Shape of the utility function (scale-free) |
| Spearman | Rank correlation of `u` and `û` (ties get average ranks) | [-1, 1], higher | Bid ordering |
| Kendall-tau | Kendall tau-b of `u` and `û` (pairwise order agreement, tie-corrected) | [-1, 1], higher | Bid ordering, robust to ties |
| sMAPE | `100 * mean(|u - û| / ((|u| + |û|) / 2))`, a term is 0 if both are 0 | [0, 200], lower | Relative error; large for low-utility bids |

- The correlations are **0** when `u` or `û` is constant or the domain has one bid (e.g. a uniform estimate before
  any offer), so an untrained model scores 0, not NaN.
- `calculate_error` returns `(rmse, spearman, kendall, pearson, smape)`; each can be switched off
  (`return_smape=False`, ...). The estimator loggers do **not** log sMAPE - log it from a subclass if needed.
- Ranking metrics vs. magnitude: a model can order bids well but miss magnitudes (good Spearman, poor RMSE) or the
  reverse - e.g. frequency models ranked competitively but had higher RMSE than several LLMs in Kuru et al. (2025).
  Report both kinds. For bid selection (iso-utility bids, Nash/Pareto search) the **ordering** matters most;
  for utility thresholds or social welfare estimates the **magnitude** matters.
- Baarslag et al. (2013) found an almost linear relation between accuracy (Pearson of bid utilities, difference
  of Pareto frontier surface) and the agent's performance, and that frequency/value models were already close to
  a perfect model in their agent-agent setting.

## Loggers

| Logger | Logs | Cost / note |
| --- | --- | --- |
| `EstimatorOnlyFinalMetricLogger` | RMSE, Spearman, Kendall, Pearson at session end, per model and side | Cheap; default for comparisons |
| `EstimatorMetricLogger` | Same metrics after every offer + curves over time (learning speed) | Expensive on large domains; extends the one above |
| `EstimatorStatisticalTestLogger` | Pairwise model differences on the final metrics: crossed bootstrap (agent, opponent, domain resampled) + Holm; heatmaps, `statistical_tests.xlsx` | Needs one of the two above; choose the reference (proposed) model before looking at results |
| `EstimatorDomainCorrelationLogger` | Spearman correlation of each final metric with domain size, number of issues, opposition, balance (permutation test + Holm) | Needs the final metrics; answers "does the model degrade in large / opposed domains?" |
| `EstimatedParetoLogger` | Precision, recall, F1 of the estimated Pareto frontier vs. the real one (binary classification of bids) | Expensive (Pareto per offer); closest to what bid selection needs |
| `EstimatedBidSpaceLogger` | Distance of each offer to the Nash and Kalai points of the **estimated** bid space | Per offer |
| `EstimatedUtilityLogger` | Estimated opponent utility, product score and social welfare of each offer | Per offer; compare with the real utility |
| `EstimatedMoveLogger` | Opponent move classification (concession, selfish, silent, ...) from the estimate vs. real moves: accuracy, precision, recall, F1, confusion matrix | Needs `MoveAnalyzeLogger` |

All estimator loggers evaluate the configured `estimators` (preference models). Behavior models inside an agent
(see [behavior-models.md](behavior-models.md)) need a custom logger (`negolog-logger`), e.g. the error of the
predicted next-offer utility.
