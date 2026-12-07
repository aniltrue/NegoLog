---
name: negolog-experiment
description: Plan, configure, run and analyze NegoLog experiments - clarifying the experiment goal, choosing the experiment type (tournament ranking, one-agent evaluation, ablation study, baseline/benchmark comparison, opponent model evaluation, learning, human-like, domain-property study, data collection), opponents, domains (opposition, balance, reservation, size, generating new ones), deadlines, repetitions, seeds, estimators, loggers and metrics, statistical significance, and interpreting results (results.csv, summary.xlsx, session logs). Use when the user wants to evaluate or compare agents or opponent models, run an ablation, write a tournament YAML, benchmark for a paper, or understand why results look the way they do.
---

# Experiments: understand the goal, design, run, analyze

Load the `negolog` skill first (domains and their metrics: `negolog/references/domains.md`). Configuration reference:
`tournament_configurations/tournament_example.yaml` (all fields with comments),
`docs/_sources/user_guide/configuration.rst.txt`, `python run.py --help`.

## 0. Understand the goal first

Infer as much as possible from the user's words and code (their agent's docstring, whether it uses `storage_dir`,
an opponent model, a reservation value...). Ask only what is still unclear, as a few focused questions, each with a
proposed default. Then state the resulting design in a few lines before running.

| Question | Why it matters | Default if unsaid |
| --- | --- | --- |
| What is evaluated: an agent, several agents, an opponent model, a component (ablation), domains? | Experiment type, pairing, estimators | One agent (type B) |
| Compared to what? (baselines, the paper's agents, earlier versions) | Targets of a comparison (type C) | MiCRO + Boulware baselines |
| Agent kind: general ANAC-style, human-like (short, `Human` domains), learning across sessions, RL/data-driven? | Domains, deadline, `learning`, train/test split | General ANAC-style |
| Objective: own utility, fairness/welfare (Nash), agreement, opponent model accuracy? | Metrics and loggers | Utility + agreement + Nash distance |
| Domain needs: reservation values? unbalanced domains? large/XL (scalability)? literature domains? something not in `domains/`? | Domain selection or generation | `NoNoise_*_1` (48), no XL |
| Scale and purpose: quick check, or paper-level results? | Number of domains/opponents, `repeat`, statistics | Quick check first, then full run |

Mapping hints: "is my agent good / beats X" -> B or C; "which component helps" -> C (ablation); "compare with paper
P" -> C with P's agents and domains; "which model estimates better" -> D; "learns over sessions" -> E; "negotiates
with humans" -> F; "estimates its own preferences" -> E2; "works in competitive / large / unbalanced domains" -> G; "need data to train" -> H. Recipes for
each type, domain decisions (opposition, balance, reservation, XL, generation) and when a custom logger is needed:
[references/experiment-types.md](references/experiment-types.md).

## 1. Design (state these choices explicitly to the user)

| Choice | Default recommendation | Why / alternatives |
| --- | --- | --- |
| Question & metric | Individual utility + agreement rate + Nash distance | Rankings change with the criterion (Renting 2025): report several. Social welfare / product score for cooperative goals. |
| Opponents | A suite from [references/opponent-suites.md](references/opponent-suites.md) (all 38 built-ins classified: type, competition year/rank, opponent modeling, randomness, learning) | Mix strategy types; include MiCRO and Boulware as baselines; plain bilateral -> ANAC 2010 top three (+2011-2012); learning -> ANL 2022-2023 top agents. |
| Domains | `NoNoise_*_1` (48) for a balanced benchmark; 3 small domains for development | Opposition/balance: `negolog/references/domains.md`; reservation `_Rv*` variants; XL only for scalability; generate with `bundle:` if missing. Catalog-only measures (filter `catalog.xlsx`, not generator targets): `ConflictLevel` (NegMAS) and `BalanceSimilarity` (MiCRO; high = harder for rank-based strategies such as MiCRO). |
| Deadline | `deadline_round` 100-500 (deterministic) | `deadline_time` only to study computation-time effects; never with busy parallel workers. |
| Pairing | `RoundRobin` to rank agents; `OneVsAll` (target agent first) to evaluate one agent, ablations, data collection | Both sides are played (A starts). |
| Estimators | none for agent evaluation | Set only to evaluate opponent models (type D); they observe, they do not change decisions. |
| Repetitions & seed | `repeat: 1` if no agent is stochastic (Rnd column in opponent-suites) and no data is collected; otherwise `repeat` >= 3; always a fixed `seed` | `learning: true` + `repeat` for repeated negotiation; more repeats for datasets. |
| Parallelism | `n_worker: -3` (or `-4`) for round deadlines | Negative = all threads minus (k - 1): `-1` all, `-2` one idle. Leave threads to the OS/main process; more workers != faster (NumPy/SciPy/sklearn agents use threads too; 1 or 4-8 workers may be as fast). `n_worker: 1` with `learning: true`. |
| Result dir | a new `result_dir` per run | **It is deleted when a run starts.** |

Minimal config (type B):

```yaml
agents: [my_agents.my_agent.MyAgent, BoulwareAgent, ConcederAgent, HardHeaded, MICROAgent, NiceTitForTat, CUHKAgent, AgentGG]
domains: ["NoNoise/Small"]          # or a list of names; or `bundle:` to generate domains
deadline_round: 200
pairing_scheme: OneVsAll
estimators: []                       # opponent models to evaluate, if any
loggers: [BidSpaceLogger, TournamentSummaryLogger, StatisticalTestLogger, FinalGraphsLogger]
repeat: 1
seed: 42
n_worker: -3                         # all threads except two
result_dir: results/my_agent_eval
```

Run: `python run.py <config.yaml>`; interrupted -> `--continue`; new loggers / opponent models on the same sessions ->
`--replay` (no agent re-run; list **all** loggers, since the logs are regenerated from the configured ones, and
loggers reading agent state do not work - `negolog-logger`, *Replay*). CLI arguments override the YAML, so an ablation reuses one base config with
`--agents <variant> <opponents...> --result-dir results/abl_<variant>`.

## 2. Loggers and metrics

See [references/metrics.md](references/metrics.md) (metrics, loggers per goal, how and why NegoLog's statistical
tests work, with their papers). Rule of thumb: always `BidSpaceLogger` +
`TournamentSummaryLogger`; add `StatisticalTestLogger` for any claim "A is better than B";
`DomainCorrelationLogger` for "depends on the domain"; `MoveAnalyzeLogger` for behavior; estimator loggers only when
`estimators` are set. Dependencies must be listed too (e.g. `BidSpaceLogger` for summary/graphs/stat tests). A metric
that no logger produces, a dataset, or a special analysis: write your own logger with the `negolog-logger` skill (or
compute simple numbers from the logs). Propose the loggers and metrics to the user from the goal.

## 3. Analyze

- Quick tables: `python .agents/skills/negolog-experiment/scripts/summarize.py <result_dir> [--agent MyAgent]`
  (per agent; per opponent and per size/opposition/balance for the focus agent).
- Ablation / baseline comparison over several OneVsAll runs:
  `python .agents/skills/negolog-experiment/scripts/compare.py results/abl_* [--reference Name] [--metric Utility]`
  (same test as `StatisticalTestLogger`: paired instances, crossed bootstrap over opponents and domains, Holm; all
  metrics; per-opponent table). Names are the agents' `name`s as logged; fix the reference before looking.
- Files: `results.csv` (one row per session), `sessions/*.csv` (one row per offer), `summary.xlsx`,
  `tournament_graphs/`, `statistical_tests/` (`statistical_tests.xlsx` + heatmaps), `domain_correlations/`,
  `opponent model/`.
- Pandas: `LogTable.load(path, "CSV").to_data_frame("TournamentResults")`; see
  `docs/_sources/tutorials/log_analysis.rst.txt`.
- Explaining a result: find the worst opponent/domain group in `summarize.py`, open 1-2 session logs of it, compare
  both utility curves over time (who conceded, when, was an acceptable offer rejected?).

## 4. Report (keep it short)

- Setup in one line (type, agents, domains, deadline, repeats, seed), then a table: utility (mean ± std), agreement
  rate, Nash distance, and significance vs. the baselines (or the full agent, for an ablation).
- Say what the numbers do **not** show (few domains, one seed, opponents seen during training, ...).
