# Experiment types (recipes)

Pick the type from the user's goal (see "Understand the goal" in `SKILL.md`), then adapt. Every config needs a fresh
`result_dir` and a fixed `seed`. Loggers in brackets are optional.

## A. Rank several agents (ANAC-style tournament)

- `pairing_scheme: RoundRobin`; agents = candidates + a suite from `opponent-suites.md`.
- Loggers: `BidSpaceLogger`, `TournamentSummaryLogger`, `StatisticalTestLogger`, `FinalGraphsLogger`
  [`DomainCorrelationLogger`, `DomainGraphsLogger`].
- Note: every agent plays every agent, so the ranking depends on who is in the pool - report the pool.

## B. Evaluate one agent

- `pairing_scheme: OneVsAll`; the **first** agent is the target, the others only play against it (both sides).
- Loggers: `BidSpaceLogger`, `TournamentSummaryLogger` [`MoveAnalyzeLogger` for behavior, `DomainCorrelationLogger`].
- Analysis: `summarize.py <dir> --agent <Name>` (per opponent and per domain property).

## C. Ablation study / baseline or benchmark comparison

Same opponents, domains, deadline, repeat and seed; **only the target agent changes**.

- One `OneVsAll` run per variant (the variant is the first agent), each with its own `result_dir`. Do not put the
  variants in one RoundRobin: they would also play each other and change each other's scores.
- Use a shared base config and override per run: `python run.py base.yaml --agents my.Variant1 <opponents...>
  --result-dir results/abl_variant1` (the arguments override the YAML).
- Variants: one class per variant, each with a unique `name`, changing one component at a time (e.g. a subclass
  that sets a class attribute or replaces the acceptance/bidding method). Include the full agent and the baselines
  (e.g. `BoulwareAgent`, `MICROAgent`, or the agent the paper compares against) as targets too.
- Compare: `python .agents/skills/negolog-experiment/scripts/compare.py "results/abl_*" --reference <FullAgent>` -
  the test of `StatisticalTestLogger` (paired instances, crossed bootstrap, Holm) across the runs.
- Caveat: the session seed is derived from the class names (`Tournament.run_session`), so stochastic opponents do
  not get identical random streams across variants. `repeat: 1` is enough only if the variants and the opponents
  are deterministic; otherwise use `repeat` >= 3.

## D. Evaluate / compare opponent models

- `estimators: [...]` (the models observe every agent's received offers; they do not change decisions).
  Include `ClassicFrequencyOpponentModel` and `BayesianOpponentModel` as references (see `negolog-opponent-model`).
- The agents are the **offer generators**: choose diverse strategy types (time-based, behavior-based, hardliner,
  stochastic); the pairing scheme matters little, `RoundRobin` gives more data.
- Loggers: `EstimatorOnlyFinalMetricLogger`, `EstimatorStatisticalTestLogger` [`EstimatorMetricLogger` per round -
  slow on L/XL; `EstimatorDomainCorrelationLogger`; `EstimatedBidSpaceLogger`/`EstimatedUtilityLogger` for use inside
  a strategy].
- Already have sessions? Add models later with `--replay` (no agent re-run).
- Studies to follow: Kuru et al. (2025) LLM-based estimation vs. frequency models, Keskin et al. (2023) CBOM, Doğru
  et al. (2025) argument-based model (`negolog-logger/references/builtin_loggers.md`, "Example studies").
- To test a model **inside** an agent instead (does it improve the outcome?), use type C with variants that differ
  only in the model.

## E. Learning / repeated negotiation

- Opponents: the ANL 2022-2023 learning agents (`opponent-suites.md`), which were designed for repeated
  negotiation.
- `learning: true`, `repeat` > 1 (each repeat is one more encounter with the same opponent), `n_worker: 1` (parallel
  workers run sessions of the same agent at the same time, breaking the order of learning).
- Train/test separation: test opponents and domains not seen in training (e.g. train `_1`, test `_2`/`_3`).
- Report learning curves (utility per repeat), not only the mean. See `negolog-agent/references/learning.md`.

## E2. Preference uncertainty

- Agents designed for it: `AgentGG`, `AhBuNeAgent`, `SAGAAgent`; NegoLog gives them the real preferences. For
  `SAGAAgent`, enable the Genetic Algorithm lines in `initiate` in a sub-class with a new `name` (see
  `opponent-suites.md`).

## F. Human-like setting

- `domains: [Human]`, `deadline_round` ~20, agents from the Human-like suite; avoid agents with very low agreement
  in 20 rounds. Agreement rate becomes a primary metric.

## G. Effect of domain properties

- Vary only one property (opposition, size, balance, reservation variant) with the others fixed, e.g.
  `NoNoise_S_OppLow_BalZero_1`, `..._OppMed_...`, `..._OppHigh_...`; enough domains per level.
- Loggers: `DomainCorrelationLogger` (Spearman, permutation test) [`DomainGraphsLogger`].
- `summarize.py` already splits the target agent's results per size/opposition/balance class.

## H. Data collection (datasets for supervised / RL / time series)

- `OneVsAll` with the agent whose perspective is needed (or `RoundRobin` for all pairs), many domains, `repeat`.
- `log_format: Parquet` for large runs; session logs are in `sessions/`. `repeat` > 1 with stochastic agents for
  more varied data.
- Large data: the **session logs are the dataset** (one file per session, read one by one); add per-offer features
  with built-in loggers (one estimator + `EstimatedUtilityLogger` for estimated opponent utilities,
  `MoveAnalyzeLogger`). A custom logger only for what the logs cannot give (e.g. RL trajectories, agent state);
  a logger that reads only offers, preferences and opponent models can also run on existing sessions with `--replay`.
  Details: `negolog-logger`, "Data collection".

## I. Data-driven experiments (examples)

Each approach has a NegoLog example; the experiment design follows the same split rule: training data and
evaluation never share domains or opponents.

| Approach | Data run | Train / fit | Evaluation |
| --- | --- | --- | --- |
| Knowledge base (`KBAgent`, `negolog-agent`) | RoundRobin in the target setting (`kb_human.yaml`: `Human` domains, 20 rounds), population filtered (low-agreement agents, evaluation opponents excluded) | `agents/KBAgent/build_kb.py` -> `kb.json` | Type B against opponents not in the KB, same deadline and domains |
| Prior knowledge (`negolog-opponent-model`, models.md) | Past sessions of the same real-life domain (empirical prior) or a fixed-pie assumption | Prior of a Bayesian model | Type D: prior vs. uniform start on held-out opponents, few offers (short deadlines) |
| Time-series forecasting (Yesevi et al. 2023; `negolog-opponent-model` behavior models) | OneVsAll with the data-collecting agent (Yesevi: `HybridAgentWithOppModel`) or RoundRobin; **one** estimator + `EstimatedUtilityLogger`, `log_format: Parquet` | Forecaster on the session logs (read file by file) | Forecast error on held-out domains / opponents vs. last-value / regression / GP baselines; then type C with the forecast inside an agent |
| Reinforcement learning (`negolog-agent/examples/rlboa`) | OneVsAll train tournaments with exploration on training domains | Experience logger + fit between tournaments | OneVsAll greedy evaluation on held-out domains each iteration (learning curve), final type C vs. baselines |
| Opponent model tuning (Doğru et al. 2025; `negolog-opponent-model`) | Sessions of the target setting (e.g. a human dataset, `Human` domains, short deadlines) | Genetic algorithm on the training sessions (offline fitness from the logs) | Type D by replay on held-out sessions: tuned vs. default parameters vs. reference models |


## Domain decisions

| Need | Domains |
| --- | --- |
| Fast development loop | 3 small: `NoNoise_S_Opp{Low,Med,High}_BalZero_1` |
| General benchmark | `NoNoise_*_1` (48: all size × opposition × balance) |
| Scalability / search in large bid spaces | add `M`/`L`/`XL`; **XL only if the question is about scale** (slow `Preference.bids`, Bayesian models, per-round estimator logging) |
| Rank-based vs. utility-based concession, side effects | unbalanced domains (`BalMed`/`BalHigh`), report per side; signs of balance in `domains/catalog.xlsx` |
| Reservation value matters (walk-away, risk) | `_RvEq/_RvA/_RvB` variants of the same domain |
| Literature comparability | `ANAC` (per year) / `Genius` |
| Property not covered (e.g. a specific opposition range, size, utility range, reservation) | generate: `bundle:` in the config (generated when the tournament starts) or `python generate_domains.py <bundle.yaml>` - fields in `domain_generator/bundle_example.yaml`; check the result with `BidSpace(a, b).calculate_opposition()` / `calculate_balance_score()` |

Opposition and balance definitions (and why they are often misread): `negolog/references/domains.md`.

## When a custom logger is needed

Only when the question's metric is not in `metrics.md` (e.g. time to first acceptable offer, concession rate per
phase, utility of rejected offers, opponent-specific statistics). Write it with the `negolog-logger` skill and list
its required loggers. Prefer computing simple metrics afterwards from `results.csv` / `sessions/*.csv`.
