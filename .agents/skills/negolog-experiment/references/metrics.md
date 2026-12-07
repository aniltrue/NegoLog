# Metrics, loggers and statistical tests

## Metrics and the loggers that produce them

| Metric | Meaning | Where |
| --- | --- | --- |
| Individual utility | Own utility of the outcome (reservation value without agreement) | `results.csv` `AgentAUtility`/`AgentBUtility` (always) |
| Opponent utility | What the opponent got | same |
| Agreement rate | Share of sessions ending in `Agreement` | `Result` column; `TournamentSummaryLogger` |
| Agreement time / rounds | Speed of agreement | `Time`, `Round` |
| Social welfare | `uA + uB` | always (`SocialWelfare`) |
| Product score | `uA * uB` (Nash product) | always (`ProductScore`) |
| Nash / Kalai distance | Distance of the outcome to the Nash / Kalai point (lower = fairer, more efficient) | `BidSpaceLogger` |
| Pareto efficiency | Whether/how close the outcome is to the Pareto frontier | `BidSpace.pareto` in your own logger; `EstimatedParetoLogger` for models |
| Moves, behavior sensitivity, awareness | DANS move types (concession, selfish, fortunate, nice, silent, unfortunate) [Hindriks2011] | `MoveAnalyzeLogger` |
| Offer utility distribution | How an agent spreads its offers | `UtilityDistributionLogger` |
| Significance between agents | Crossed bootstrap over opponents and domains, Holm-corrected, per metric [Owen2007, Holm1979] | `StatisticalTestLogger` (needs `BidSpaceLogger`) |
| Effect of domain properties | Spearman vs. size, issues, opposition, \|balance\| (permutation test, Holm) [PhipsonSmyth2010]; definitions in `negolog/references/domains.md` | `DomainCorrelationLogger` |
| Agent-vs-agent heatmaps | Pairwise utilities, agreement | `FinalGraphsLogger`, per domain `DomainGraphsLogger` |
| Opponent model accuracy | RMSE, Spearman, Kendall, Pearson (final / per round) [Baarslag2013, Keskin2023] | `EstimatorOnlyFinalMetricLogger`, `EstimatorMetricLogger` |
| Model significance / domain effect | Crossed bootstrap over AgentA, AgentB, domains [OwenEckles2012]; Spearman permutation test | `EstimatorStatisticalTestLogger`, `EstimatorDomainCorrelationLogger` (need `EstimatorOnlyFinalMetricLogger` or `EstimatorMetricLogger`) |
| Estimated Nash/Kalai, estimated utilities, move prediction | Usefulness of a model inside a strategy (move prediction: accuracy, F1, confusion matrix) | `EstimatedBidSpaceLogger`, `EstimatedUtilityLogger`, `EstimatedMoveLogger` (needs `MoveAnalyzeLogger`) |

## Recommended loggers per goal

| Goal | Loggers | Report |
| --- | --- | --- |
| Rank agents / "A beats B" | `BidSpaceLogger`, `TournamentSummaryLogger`, `StatisticalTestLogger`, `FinalGraphsLogger` | Utility, agreement, Nash distance + adjusted p-values |
| One agent / ablation / baseline | `BidSpaceLogger`, `TournamentSummaryLogger` (+ `scripts/compare.py` across runs) | Mean differences vs. the reference with crossed-bootstrap p-values |
| Behavior (why it wins/loses) | + `MoveAnalyzeLogger` [`UtilityDistributionLogger`] | Move distribution, sensitivity, awareness |
| Domain dependence | + `DomainCorrelationLogger` [`DomainGraphsLogger`] | Correlations with opposition, size, \|balance\| |
| Opponent model accuracy | `EstimatorOnlyFinalMetricLogger`, `EstimatorStatisticalTestLogger` [`EstimatorDomainCorrelationLogger`; `EstimatorMetricLogger` for curves] | RMSE + rank correlations, final and over time |
| Opponent model usefulness | + `MoveAnalyzeLogger`, `EstimatedMoveLogger`, `EstimatedBidSpaceLogger` | Estimated vs. real Nash/Kalai, move prediction |
| Data collection / custom analysis | own logger (`negolog-logger` skill) | - |

Write a **custom logger** (with the `negolog-logger` skill) when the metric or data is not logged above - e.g. a
dataset of offers/states for training, per-phase concession rates, time to the first acceptable offer, utilities of
rejected offers, opponent-specific statistics. Simple session-level numbers can also be computed afterwards from
`results.csv` / `sessions/*.csv` without a logger.

## Statistical tests (how NegoLog tests, and why)

Read the docstrings of `nenv/logger/StatisticalTestLogger.py`, `DomainCorrelationLogger.py`,
`EstimatorStatisticalTestLogger.py`, `EstimatorDomainCorrelationLogger.py` before explaining or changing a test; cite
the papers below, not general textbooks.

- **Agents** (`StatisticalTestLogger`): paired on instances (same opponent, domain, side; repetitions averaged; the
  sessions between the two compared agents excluded). The mean difference's standard error comes from the **crossed
  (pigeonhole) bootstrap** that resamples domains and opponents independently [Owen2007]; two-sided normal p-value;
  **Holm** correction over the comparisons of each reference agent [Holm1979]. Instances sharing a domain or an
  opponent are correlated, so session-level paired t-tests / Wilcoxon over-report significance - do not use them for
  claims. A factor with < `min_levels` (3) levels is not resampled; a single domain or opponent limits the claim to
  it.
- **Choose the reference (proposed agent / full model) before seeing the results**, otherwise the Holm correction is
  invalid.
- **Domain dependence** (`DomainCorrelationLogger`): unit = domain (metric averaged per domain); Spearman correlation;
  permutation p-values (exact when feasible, otherwise `(count + 1) / (n + 1)`) [PhipsonSmyth2010]; Holm over the
  four characteristics. Correlations are marginal: correlated characteristics (e.g. larger domains with higher
  opposition) cannot be separated - use a balanced domain set or a bundle.
- **Opponent models** (`EstimatorStatisticalTestLogger`): paired on sessions (all models see the same offers);
  crossed bootstrap over AgentA, AgentB and domains [OwenEckles2012]; Holm per reference model.
- **Across runs** (ablation, baselines): `scripts/compare.py` applies the same test as `StatisticalTestLogger` to the
  target agents of several OneVsAll runs.

References:

- [Owen2007] Owen, A. B. (2007). The pigeonhole bootstrap. Annals of Applied Statistics, 1(2), 386-411.
- [OwenEckles2012] Owen, A. B., Eckles, D. (2012). Bootstrapping data arrays of arbitrary order. Annals of Applied
  Statistics, 6(3), 895-927.
- [Holm1979] Holm, S. (1979). A simple sequentially rejective multiple test procedure. Scandinavian Journal of
  Statistics, 6(2), 65-70.
- [PhipsonSmyth2010] Phipson, B., Smyth, G. K. (2010). Permutation p-values should never be zero. Statistical
  Applications in Genetics and Molecular Biology, 9(1), 39.
- [Baarslag2013] Baarslag, T., Hendrikx, M., Hindriks, K., Jonker, C. (2013). Predicting the performance of opponent
  models in automated negotiation. WI-IAT 2013, 59-66.
- [Keskin2023] Keskin, M. O., Buzcu, B., Aydoğan, R. (2023). Conflict-based negotiation strategy for human-agent
  negotiation. Applied Intelligence, 53(24), 29741-29757.
- [Hindriks2011] Hindriks, K., Jonker, C., Tykhonov, D. (2011). Let's DANS! An analytic framework of negotiation
  dynamics and strategies. Web Intelligence and Agent Systems, 9(4). (see `negolog/references/literature.md`)

## Interpretation tips

- High utility with a low agreement rate = hardliner behavior; check it against other hardliners.
- Compare agents on the **same** opponents, domains and sides (RoundRobin, or OneVsAll for each candidate).
- With few domains/opponents, significance tests have little power - say so rather than over-claiming.
- Per-round estimator logging (`EstimatorMetricLogger`) on XL domains and long deadlines is slow; use the final-only
  logger, or replay later.
