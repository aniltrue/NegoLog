# Built-in loggers (`nenv/logger/`)

Check here before writing a new logger: the metric may already exist, or a built-in logger may be the right
dependency or base class. Sources: `nenv/logger/<Name>.py`; `catalog.py --kind loggers` prints the Web UI tooltips.

**Cost**: per offer = runs in `on_offer` on every offer (slows long sessions); per session = `on_agreement` / `on_failure` /
`on_session_end`; end = `on_tournament_end` only. **Replay**: all built-in loggers read only the offers, the
preferences and the opponent models, so they all work with `replay: true`.

## Agent performance

| Logger | Needs | Cost | Logs (namespace: columns) | Files |
| --- | --- | --- | --- | --- |
| `BidSpaceLogger` | - | per offer (cheap) | `Session`: `NashDistance`, `KalaiDistance`; `TournamentResults`: same for the outcome (reservation bid / values on failure) | - |
| `TournamentSummaryLogger` | `BidSpaceLogger` | end | - | `summary.xlsx` (sheets *Summary*, *Summary Agreement*, *Summary without Error*: per agent Avg/Median/Std of utility, opponent utility, acceptance time, round, product score, social welfare, Nash/Kalai distance, `AgreementRate`, counts of `Agreement` / `Failure` / `Error` / `TimedOut`) |
| `FinalGraphsLogger` | `BidSpaceLogger` | end | - | `tournament_graphs/`: agent-vs-agent and agent-vs-domain heatmaps (+ CSV); `domain_sep` constructor argument (number of domains per graph) |
| `DomainGraphsLogger` (subclass of `FinalGraphsLogger`) | `BidSpaceLogger` | end | - | `domains/Domain<name>/`: the heatmaps domain by domain |
| `UtilityDistributionLogger` | - | per session | `UtilityDist`: `Agent{A,B}{Mean,Std,Max,Min}[Opponent]Utility` of the offers | utility scatter graphs in the result dir and `domains/Domain<name>/` (with Pareto) |
| `MoveAnalyzeLogger` | - | per offer | `Session`: `Move` (DANS move of the offer); `MoveAnalyze`: `BehaviorSensitivity{A,B}`, `Awareness{A,B}`, `MoveCorrelation{A,B}`, move distribution per side | - |
| `StatisticalTestLogger` | `BidSpaceLogger` | end (bootstrap, slow with many agents) | - | `statistical_tests/`: `statistical_tests.xlsx` + significance heatmaps; crossed bootstrap + Holm. Parameters as class attributes (`alpha`, `holm`, `n_bootstrap`, `min_levels`, `seed`) - change them in a subclass |
| `DomainCorrelationLogger` (subclass of `StatisticalTestLogger`) | `BidSpaceLogger` | end | - | `domain_correlations/`: `domain_correlations.xlsx` + heatmaps; Spearman + permutation test per domain characteristic (size, issues, opposition, balance from `domains.xlsx`) |

## Opponent model accuracy (only with `estimators` configured; namespace = estimator name)

| Logger | Needs | Cost | Logs | Files (`opponent model/`) |
| --- | --- | --- | --- | --- |
| `EstimatorOnlyFinalMetricLogger` | - | per session | `<Estimator>`: `RMSE`, `Spearman`, `KendallTau`, `Pearson` (mean of both sides) | `estimator_summary.xlsx` |
| `EstimatorMetricLogger` (subclass of the above) | - | per offer (**expensive**: all bids per offer) | `<Estimator>` in the session log: per side and combined metrics after each offer | the above + `estimator_{rmse,spearman,kendall_tau,pearson}[_until_median_round]` line graphs (+ CSV) |
| `EstimatorStatisticalTestLogger` | `EstimatorOnlyFinalMetricLogger` (or `EstimatorMetricLogger`) | end | - | `statistical_tests/`: models compared on final metrics (+ `SMAPE` if logged) |
| `EstimatorDomainCorrelationLogger` | as above | end | - | `domain_correlations/`: estimator metrics vs. domain characteristics |
| `EstimatedUtilityLogger` | - | per offer | `<Estimator>`: `EstimatedAgent{A,B}Utility`, `Agent{A,B}Estimated{ProductScore,SocialWelfare}` | `estimator_names.xlsx` |
| `EstimatedBidSpaceLogger` | - | per offer (builds an estimated `BidSpace`) | `<Estimator>`: `Agent{A,B}Estimated{Nash,Kalai}Distance`; tournament: `Estimated{Nash,Kalai}Distance` | - |
| `EstimatedParetoLogger` | - | per offer (**expensive**: estimated Pareto per offer) | `<Estimator>`: Pareto precision / recall / F1, estimated opposition and balance | `pareto_estimation_results.csv` |
| `EstimatedMoveLogger` | `MoveAnalyzeLogger` | per offer | `<Estimator>`: `Agent{A,B}EstimatedMove` | `estimator_move_performance.xlsx`, move confusion-matrix heatmaps |

### Example studies (estimator comparison)

- **Kuru, Doğru, Doğan & Aydoğan (2025)**, *Evaluating Theory-of-Mind in LLMs through opponent modeling*, IVA '25,
  doi:10.1145/3717511.3747081 - done with NegoLog: LLM-based preference estimation from offer histories compared with
  frequency models (Frequentist, Scientist / windowed); results differ by domain properties (LLMs better in balanced
  or small domains with moderate opposition, frequency models competitive at high opposition). Template for comparing a new (e.g. LLM) model with built-in estimators.
- **Keskin, Buzcu & Aydoğan (2023)**, *Applied Intelligence* - Conflict-Based Opponent Model (CBOM,
  `ConflictBasedOpponentModel`) against other models, with ranking metrics (Spearman, Kendall) for short / few-offer
  negotiations.
- **Doğru, Keskin & Aydoğan (2025)**, *ACM TiiS* 15(1), doi:10.1145/3691643 - argument-based extension of the
  windowed frequentist model compared with offer-only models in human-agent negotiations.

Same pattern in NegoLog: run the sessions once, add the models with `--replay`, and report
`EstimatorOnlyFinalMetricLogger` (+ `EstimatorMetricLogger` for curves), `EstimatorStatisticalTestLogger` and
`EstimatorDomainCorrelationLogger` (`negolog-opponent-model`, "Fair evaluation protocol").

## Using them in your logger

- **Read their columns**: declare the logger in `dependencies()`; the tournament orders the loggers so the columns
  exist in `final_row` (`on_session_end`) and `tournament_logs` (e.g. `final_row["TournamentResults"]["NashDistance"]`,
  `tournament_logs.to_data_frame("MoveAnalyze")`). A subclass of a dependency satisfies it; a missing one raises
  `ValueError` when the tournament starts.
- **Extend them**: subclass and override (e.g. `StatisticalTestLogger` with other `alpha`; `DomainGraphsLogger`
  extends `FinalGraphsLogger`). Keep the parent's columns so its dependents still work.
- **Share a namespace with care**: estimator namespaces are shared by several loggers; filter your own columns with
  `.reindex(columns=[...]).dropna()` as `EstimatedBidSpaceLogger.on_session_end` does.
- **Same metric, new view**: aggregate their columns in `on_tournament_end` instead of recomputing them per offer.
