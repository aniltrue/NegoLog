---
name: negolog-logger
description: Write or modify a NegoLog logger (nenv.logger.AbstractLogger) - custom metrics, per-offer or per-session logs, tournament summaries, graphs, or exporting datasets of offers/sessions for time-series models, supervised learning or reinforcement learning. Use when the user wants to measure something new, collect data from negotiations, add a metric to a finished tournament (replay), choose output file or graph formats, analyze logs with pandas/scipy/scikit-learn, or asks which built-in logger produces a metric.
---

# Logger development

Load the `negolog` skill first. Tutorial with a full example: `docs/_sources/tutorials/logger.rst.txt`.

## Workflow

1. **Does it exist?** [references/builtin_loggers.md](references/builtin_loggers.md) lists every built-in logger
   with its dependencies, cost, columns and files. Reuse its columns via `dependencies()` or subclass it.
2. **Where is the metric computed?** Per offer (`on_offer`, session log), per session (`on_session_end`, tournament
   log) or over the tournament (`on_tournament_end`, files and graphs). Prefer the cheapest level that works.
3. **Replay-safe?** Decide now (see *Replay* below) and say it in the docstring.
4. **Start from a template**: [assets/metric_logger_template.py](assets/metric_logger_template.py) (metric: session
   log column, tournament column, per-agent summary, curve graph) or
   [assets/dataset_logger_template.py](assets/dataset_logger_template.py) (one row per offer into one Parquet file;
   small datasets only).
5. **Use the nenv helpers** (BidSpace, Preference, opponent models, moves, graphs, LogTable):
   [references/nenv_usage.md](references/nenv_usage.md), which also gives the code style.
6. **Choose output formats**: [references/data_and_formats.md](references/data_and_formats.md) (Excel / CSV /
   Parquet, PNG / SVG / plotly, pandas / scipy / scikit-learn idioms).
7. **Verify** (below).

## Callbacks (override only what you need)

Order in a session: `before_session_start` -> `on_offer` (each offer) -> `on_accept` + `on_agreement` **or** `on_failure` ->
`on_session_end`; after all sessions: `on_tournament_end`. Loggers run in dependency order.

| Callback | When | Its return goes to |
| --- | --- | --- |
| `initiate()` | once, logger created (instead of `__init__`) | - |
| `before_session_start(session)` | before each session: reset per-session state here | list of your namespaces |
| `on_offer(agent, offer, time, session)` | after each **offer** (`agent` is `'A'`/`'B'`); the `Accept` is not passed | that offer's row of the **session log** |
| `on_accept(agent, offer, time, session)` | the **Accept** action, before the session log is saved | the `Accept` row of the **session log** |
| `on_agreement(agent, offer, time, session)` | agreement (after `on_accept`); the session log is already saved and the agents terminated | **tournament** row (not the session log) |
| `on_failure(time, session)` | no agreement: `Failure`, `Error` or `TimedOut`; outcome = reservation bid / values | **tournament** row |
| `on_session_end(final_row, session)` | after the above; `final_row` holds all columns so far | **tournament** row |
| `on_tournament_end(tournament_logs, agent_names, domain_names, estimator_names)` | once, main process | files via `self.get_path(...)` |
| `dependencies()` (static) | loggers whose columns you read; they must also be configured | `frozenset({...})` |

Rows are `{"Namespace": {"Column": value}}`; return `{}` for nothing. `final_row["TournamentResults"]` in
`on_session_end`: `AgentA`, `AgentB`, `Round`, `Time`, `NumOffer`, `Who`, `Result` (`Agreement` / `Failure` /
`Error` / `TimedOut`), `AgentAUtility`, `AgentBUtility`, `ProductScore`, `SocialWelfare`, `BidContent`,
`ElapsedTime`, `DomainName`, `DomainSize`, `IssueSize`, `FilePath`, `DeadlineTime`, `DeadlineRound` (the last six
are not there yet in `on_agreement` / `on_failure`), plus the columns of the dependencies (e.g. `NashDistance`,
`KalaiDistance` from `BidSpaceLogger`). The tournament log also gets `SessionRealTime`.

## Replay - critical for loggers

`replay: true` (`python run.py config.yaml --replay`) re-runs the loggers and opponent models on the existing session
logs of a result directory **without running the agents** - the standard way to add a metric to a finished
tournament. Three consequences:

- **Agent state is not there.** Only the offers, `preference`, `estimators`, `last_received_bids`,
  `action_history`, `bidSpace`, `round` and `session_log` are rebuilt from the log. Attributes an agent sets itself
  (parameters set in `initiate`, a trajectory, its own opponent model) keep their constructor values or do not
  exist: `getattr(agent, "x", default)` then **silently gives wrong values** (verified: 0.0 instead of 0.4). A logger
  that reads agent state is not replay-safe: say so in its docstring (`**Note**: ... does not work with replay`).
- **The logs are regenerated from the configured loggers only.** `--replay --loggers MyLogger` drops the columns
  of all other loggers (e.g. `NashDistance`, `MoveAnalyze`) from the session and tournament logs. Replay with the
  **full** logger list plus the new one.
- Same `log_format` as the original run. `Error` / `TimedOut` outcomes and the elapsed times come from the previous
  logs; time-based values are the logged ones, not new measurements.

The test template checks replay (same columns without the agents).

## Rules that prevent silent bugs

- **Parallel sessions** (`n_worker != 1`): session callbacks run in worker processes, `on_tournament_end` in the main
  process. Never read `self.<something>` set in session callbacks from `on_tournament_end`; pass values through the
  returned rows or `save_session_data(session, data)` -> `load_session_data(row)`. Row order = completion order.
- Reset per-session state in `before_session_start`.
- **Agent perspective**: every agent appears as `AgentA` and as `AgentB`. Per-agent results must combine both sides
  (pandas idiom in `data_and_formats.md`); `A`-only aggregation silently halves the data.
- Use your own namespace(s); with Excel logs a namespace is a sheet (max 31 chars). Shared namespaces (estimator
  names): select your columns with `.reindex(columns=[...])`.
- Filter `Result` explicitly: `!= "Agreement"` covers `Failure`, `Error` and `TimedOut`; `== "Failure"` misses the
  last two.
- Keep `on_offer` cheap (runs on every offer; logger time does not count for the deadline but slows the tournament).
  Use `session.bidSpace`; never build a `BidSpace` or call `calculate_error` per offer unless the metric needs it.
- Read session files in `on_tournament_end` with `self.load_session_log(row)`, never by building paths yourself.
- Outputs only under `self.get_path(...)`, in your own sub-directory; graphs only in `on_tournament_end`.
- Do not modify `nenv/logger/` built-ins unless asked: subclass them in your own module.

## Data collection (datasets, knowledge bases, time series, RL, model tuning)

Uses of the data: knowledge base (`negolog-agent`, KBAgent), time-series forecasting of the opponent (Yesevi et al.
2023, `negolog-opponent-model/references/behavior-models.md`), tuning an opponent model (Doğru et al. 2025,
`negolog-opponent-model`), RL experiences (`negolog-agent/examples/rlboa/`). Experiment designs for each:
`negolog-experiment/references/experiment-types.md`, "Data-driven experiments".

- **Large data: use the session logs, not a dataset logger.** A tournament already writes one log per session
  (every offer, both utilities, `BidContent`, and the per-offer columns of the configured loggers). Run with
  `log_format: Parquet` and read the session files **one by one** (`data_and_formats.md`, "Large datasets"). A
  logger that gathers all rows and concatenates them in `on_tournament_end` runs out of memory on large tournaments.
- **Small data**: [assets/dataset_logger_template.py](assets/dataset_logger_template.py) writes one
  `offer_dataset.parquet` (one row per offer, labeled with the session outcome). Not recommended for large data.
- **Observable features only.** The agent never knows the opponent's preferences, so features of the opponent's
  utility must be *estimates*: configure **one** estimator (e.g. `ClassicFrequencyOpponentModel`) and
  `EstimatedUtilityLogger` (per-offer `EstimatedAgent{A,B}Utility` in the session log), and use the same model
  inside the agent. Yesevi et al. (2023) collected their data this way, with the estimator loggers and one selected
  estimator. True opponent utilities are labels only.
- Pairing: `OneVsAll` for data from one agent's perspective (the agent first), `RoundRobin` for population data
  (knowledge base, general forecaster). Use the deadline and domains of the target setting; filter the population on
  purpose and record why (KBAgent: 20 rounds, `Human` domains, agents with < 25% agreements excluded;
  `agents/KBAgent/build_kb.py` builds its KB from `results.csv` + `sessions/*.csv`).
- Rebuild bids with `nenv.SessionReplay.parse_bid(BidContent)`, preferences with
  `nenv.Preference.domain_loader(domain_name)`. More features: moves (`MoveAnalyzeLogger`, `nenv.utils.get_move`),
  one-hot bids (`preference.vectorize`), ranks of bids in the own utility function for domain independence (KBAgent).
- Split train/test by domain and opponent, not by session/offer. Record the seed and config next to the data.
- RL experiences (state, action, reward) read the agent's trajectory attribute in `on_session_end`, the reward from
  `final_row` - see `negolog-agent/examples/rlboa/experience_logger.py`. This is **not** replay-safe: collect it in a
  normal run.

## Verify

`python .agents/skills/negolog/scripts/quick_run.py --agents BoulwareAgent HardHeaded --loggers my_logger.MyLogger --n-worker 2`
and open the produced files in the result directory. Running with `--n-worker 2` catches the parallel pitfalls. For a
replay-safe logger, also replay a finished result directory with the full logger list and compare the columns.

pytest tests: [references/testing.md](references/testing.md) and
[assets/test_logger_template.py](assets/test_logger_template.py) (ask / remember per `AGENTS.md`).
