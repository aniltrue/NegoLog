# Changelog

All notable changes of NegoLog are documented in this file.

## [2.0.1] - 2026-12-08

### Fixed

- **BidSpace**: Pareto-Frontier calculation with a floating-point tolerance.
- Fixes in **AgentBuyog**, **BuyogOpponentModel**, **AgentGG**, **Atlas3**, **HardHeaded**, **IAMhaggler**, **LuckyAgent2022**, **MiCRO**, **NiceTitForTat**, **ParsAgent** and **ParsCat**.

### Changed

- **AgentBuyog**: The multilateral logic of the original (two opponents, the bids offered by both opponents) is kept
  via `NUMBER_OF_OPPONENTS` (1 in bilateral NegoLog sessions) and `receive_message(sender, bid, t)`. The Kalai point is
  updated at every `KALAI_UPDATE_INTERVAL` (5) offers of the opponent, instead of every offer, for large domains.

## [2.0.0] - 2026-12-07

NegoLog 2.0 is a major revision of 1.0.2. The tournament mechanism, the log files, the opponent models and several
agents (incl. bug fixes and the reservation value) have been reworked. Therefore, **the results of 2.0 are not directly
comparable with the results obtained by 1.0.2**. See [Migrating from 1.0.2](#migrating-from-102).

### Breaking Changes

A summary of the main changes; see [Changes](#changes) for the details.

- **Parallel sessions**: The sessions run in parallel worker processes (`n_worker`), which shortens large tournaments
  significantly.
- **Replay & Continue**: A finished tournament can be replayed from its session logs to evaluate new opponent models
  or loggers without running the agents again; an interrupted tournament can be continued.
- **New agents & opponent models**: Twelve agents (incl. the ANAC 2010 top three and the ANL 2022 and 2023 winners)
  and nine opponent models (incl. CUHK, three COMB variants and the GeniusWeb / ANL frequency models).
- **Modernized domain generator**: The domain generator is reworked and improved: validated requests with the target
  size, opposition and balance score, and a domain catalog. A domain bundle generates a domain for each combination of the given
  ranges via a YAML file or CLI (`generate_domains.py`). The domains can be grouped into namespaces (e.g.,
  `domains/Bundles/Small/`), and a tournament can be given a whole namespace. The domains can be written for
  Genius, GeniusWeb, NegMAS and NEGOTIATOR, too (`--platforms`, `convert_domains.py`).
- **New bundled domains**: The previous 66 domains are replaced by 719 domains of two groups:
  - **Generated domains** (576): Synthetic domains for each combination of noise, size (S, M, L and XL
    up to 50,000 bids), opposition, balance score and reservation values, with three samples each. Their names explain
    the classes (e.g., `NoNoise_S_OppMed_BalZero_2` instead of `0`), so a balanced domain set can be selected for a
    benchmark.
  - **Literature domains** (143): Converted from the ANAC competitions (2010 - 2016 and 2022), other negotiation
    frameworks (Genius, GeniusWeb, NEGOTIATOR), human-agent negotiation studies (Holiday) and negotiation dialogue
    datasets (CaSiNo, Deal or No Deal, CraigslistBargain, Job Interview); their descriptions cite the sources.
- **Domain measures**: Besides the opposition and the balance score, the conflict level of NegMAS and the balance
  values of the MiCRO analysis describe each domain in the catalog, `specs.json` and the Web UI.
- **Reservation bid**: A domain may define a reservation bid, which is the outcome of a session without an agreement
  as if it was accepted.
- **Vectorized utilities**: The utilities of all bids are calculated via matrix multiplication, which speeds up the
  bid space analysis and the opponent model evaluation.
- **Flexible logs**: CSV, Parquet or Excel logs via `LogTable`, which builds data frames (e.g., training data) from the
  logs; the loggers can declare their dependencies.
- **Pairing schemes**: The negotiations are determined by a customizable pairing scheme, e.g., `OneVsAll` for
  Reinforcement Learning or data collection.
- **Repeated negotiation**: With `learning: true`, the agents get the opponent name and their own storage directory
  to learn across the sessions. Otherwise, the opponent name is `None`.
- **New assessment metrics**: Pearson, SMAPE, and the estimated opposition & balance score of the opponent models.
- **Statistical tests**: The new `StatisticalTestLogger` and `EstimatorStatisticalTestLogger` test whether the
  differences between the agents and between the opponent models are significant via the crossed bootstrap with the
  Holm correction for each reference agent or model. `DomainCorrelationLogger` and
  `EstimatorDomainCorrelationLogger` test the Spearman correlations between the performance of the agents or the
  opponent models and the domain characteristics.
- **Redesigned Web UI**: A new interface with a light/dark theme, help tips generated from the docstrings, and a
  resource-based Web API.
- **Validated configuration & CLI**: The configuration is validated before the tournament starts, and each field is
  also a command-line argument of `run.py`.
- **Documentation & tutorials**: Rewritten documentation with user guides, step-by-step tutorials and the complete API
  reference.
- **AI-assisted development**: `AGENTS.md` and seven skills for AI coding assistants (Claude Code, Codex, Cursor,
  Copilot, ...) to develop agents, opponent models, loggers, learning agents, experiments and the NegoLog core,
  grounded in the built-in components and the literature, with a knowledge graph of the components.
- **Faithful implementations**: The built-in agents and opponent models are revised according to their papers and
  original implementations.
- **Modern Python**: Python 3.11-3.13 with NumPy 2, pandas 3 and plotly 7.

### Changes

#### Core

- **Parallel sessions**: The sessions can run in parallel worker processes (`n_worker`; negative values count from
  all threads: `-1` uses all threads, `-2` leaves one idle, and so on; `-3` or `-4` is recommended). The tournament
  prints the number of workers and threads. A session whose worker process is killed is replayed from its journal.
- **Time-outs**: A timed-out agent is killed immediately. If it does not terminate in 1 second (e.g., stuck in a native
  code), its worker process is killed; without parallel sessions, the call is abandoned with a warning instead of
  blocking the tournament. An error raised by an agent while it is killed is logged as `TimedOut`.
- **Replay**: A finished tournament can be replayed from its session logs (`--replay`) to evaluate new opponent models
  or loggers without running the agents again. The opponent models receive the offers at the same negotiation time.
  `SessionLogs` is replaced by `SessionReplay`.
- **Continue**: An interrupted tournament can be continued (`--continue`). The completed negotiations are read from the
  tournament log, and only the missing ones are run.
- **Pairing schemes**: The negotiations of a tournament are determined by a pairing scheme (`pairing_scheme` option
  with `nenv.PairingScheme`): `RoundRobin` (default, ANAC-style), `OneVsAll` (the first agent negotiates with each
  other agent, e.g., for Reinforcement Learning or data collection) or your own `AbstractPairingScheme`.
- **Repeated negotiation (learning)**: The new `learning` option (default `false`) enables the agents to learn across
  the sessions, as in the learning tracks of ANAC.
  - With `learning: true`, `initiate(opponent_name)` and `terminate(is_accepted, opponent_name, t)` get the name of
    the opponent, and each agent gets its own storage directory `AbstractAgent.storage_dir`
    (`agent_storage/<tournament name>/<agent name>/`, the tournament name is the last folder of `result_dir`) to keep
    its data between the sessions. Otherwise, both are `None` (previously, the opponent name was always given).
  - The storage of the tournament is deleted when a new tournament starts, and kept for `--continue` and `--replay`.
  - `SessionManager(..., storage_dir=None)` and `Session(..., learning=False)` for the Python API;
    `TournamentConfig.tournament_name` gives the tournament name.
  - The Web UI has a *Learning* setting; a new tutorial shows a learning agent.
- **Reservation bid**: A domain may define a reservation bid, which is the outcome of a session without an agreement
  as if it was accepted. `Preference.reservation_value` is the utility of the reservation bid, or **0** without it, so
  the loggers and the agents can use it directly.
  - The profile JSON files define the optional `reservationBid` (the same issue-value dictionary in both profiles)
    instead of `reservationValue`. `specs.json` gives it as `ReservationBid`.
  - Without an agreement (`Failure`), `BidContent` is the reservation bid and each agent gets its reservation value.
    On `Error` and `TimedOut`, the agent which caused it still gets 0.
  - `Preference.reservation_bid`; `EditablePreference(issue_weights, issues, reservation_bid=None, ...)` and
    `set_reservation_bid(bid)` instead of `set_reservation_value(value)`.
  - `AbstractAgent.make_offer(bid)` creates the `Offer` of a bid, or of the reservation bid if the bid is worse than
    the reservation value. The tutorials, the README and the agent template use it, and
    `nenv.utils.reservation_floor` applies it to the offers of the built-in agents.
- **Validated tournament configuration**: `TournamentConfig` ([pydantic](https://docs.pydantic.dev/)) validates the
  configuration in the same way for the YAML files, the command line and the Web UI. `Tournament(config)` takes a
  `TournamentConfig` instead of separate arguments; use `load_tournament_config(path_or_dict, overrides)` to create it.
  - Unknown fields, invalid class names, missing deadlines, non-positive round limits, etc. are reported before the
    tournament starts.
  - The agents, domains, loggers and opponent models keep the given order (previously, sets), and the duplicated ones
    are removed.
  - The example configuration is moved to `tournament_configurations/tournament_example.yaml`.
- **New CLI**: Each configuration field is also a command-line argument of `run.py` (e.g., `--deadline-round 50`,
  `--no-shuffle`). The arguments override the YAML file, and the YAML file is optional.
- **Per-session seeds**: Each session has its own seed generated from the tournament seed, so the results do not depend
  on the order of the sessions. The repeated negotiations have distinct session logs (e.g., `*_repeat2`), and the
  tournament log keeps their paths in `FilePath` column.
- **Faster agents**: The agent callbacks run without tracing; `KillableThread` kills a timed-out thread by raising
  `SystemExit` in it (again until it terminates) instead of tracing each line, which made the agents several times
  slower. Iterating over a `Bid` (e.g., `Preference.get_utility`) is linear in the number of issues (previously,
  quadratic). For example, an AgentKN session is about 10 times faster with the same offers.
- **Bid & bid space API**:
  - `Bid` equality and hashing compare the complete bid content.
  - `BidSpace.kalai_score` is renamed to `kalai_social_welfare`.
  - `BidSpace.get_common_bid(utility_a, utility_b)`: The bid whose utilities are the closest to the given target
    utilities (a target which is `None` is ignored).

#### Opponent Models

- **New opponent models**:
  - `CUHKOpponentModel`: The value-frequency model of CUHKAgent, with equal issue weights. The value counts stop after
    100 distinct bids.
  - `StepwiseCOMBOpponentModel`, `ExpectationCOMBOpponentModel` and `RegressionCOMBOpponentModel` (Chang & Fujita,
    2024) with the abstract `AbstractCOMBOpponentModel`.
  - `SmithFrequencyOpponentModel`: The frequency model of Agent Smith (van Galen Last, 2012) as in Genius.
  - `ANLFrequencyOpponentModel`: The frequency model of the ANL 2022 template agent (GeniusWeb), which is also used by
    ChargingBoul, Agent007, ExploitAgent and AntHeartAgent.
  - `GahboninhoOpponentModel`: The opponent model of Gahboninho as in Genius.
  - `GeniusWebFrequencyOpponentModel`: The default frequency model of GeniusWeb with equal issue weights.
  - `BuyogOpponentModel`: The opponent model of AgentBuyog, extracted from the agent.
- **Five assessment metrics**: `AbstractOpponentModel.calculate_error` returns *(RMSE, Spearman, Kendall-Tau, Pearson,
  SMAPE)*. Each metric can be disabled via its `return_*` flag. Tied utilities receive tied ranks (no random tie
  breaking), and undefined correlations (e.g., constant utilities) are 0.
- **Uniform initial estimation**: `EstimatedPreference` is a subclass of `EditablePreference` and starts from uniform
  weights for all opponent models. In 1.0.2, the estimation started from the inverse of the agent's own preferences
  (`1 - weight`), which assumes opposite preferences. `initiation_mode` also provides `Opposite` and `Same` for testing
  purposes (e.g., baselines).
- **Faithful implementations**: The opponent models are revised according to their original papers and
  implementations.
  - `ClassicFrequencyOpponentModel` follows the learner of HardHeaded exactly, and normalizes the issue weights to sum
    to 1.
  - `WindowedFrequencyOpponentModel` uses the parameters of the later version of the model (Sanchez-Anguix et al.,
    2021): window size 25, alpha 5 and beta 3. The model is no longer frozen after *t > 0.8*.
  - `BayesianOpponentModel` predicts the opponent's utility at time *t* as `1 - 0.9 * t`, so it does not need the
    deadline.
  - `ConflictBasedOpponentModel` follows Algorithm 1 and Equations 2-3 of Keskin et al. (2023): each offer is
    compared with all previous offers, and the initial belief is an arbitrary (domain) ordering.
- **New package**: The built-in opponent models are moved from `nenv.OpponentModel` to the top-level
  `opponent_models` package, in the same way as `agents` (e.g., `from opponent_models import BayesianOpponentModel`).
  `nenv.OpponentModel` is a module with `AbstractOpponentModel`, and `EstimatedPreference` is moved to
  `nenv.EstimatedPreference`; both are also importable from `nenv` directly.

#### Agents

- **New agents**:
  - **AgentK** (Kawaguchi et al., 2012), ANAC 2010 winner: Compromises towards the estimated maximum utility of the
    opponent's offers, with a probabilistic acceptance.
  - **Yushu** (An & Lesser, 2012), ANAC 2010 runner-up: Conservative concession depending on the estimated remaining
    rounds and the competitiveness of the opponent.
  - **Nozomi** (ANAC 2010 third place; Baarslag et al., 2012): Changes its previous offer value by value within a
    utility window.
  - **Gahboninho** (Ben Adar et al., 2013), ANAC 2011 runner-up: Puts pressure on the opponent depending on its
    estimated noise, and offers the best received bid in the last rounds.
  - **AgentLG** (ANAC 2012 runner-up; Williams et al., 2014): Cycles through its best bids and slowly allows lower
    bids depending on the opponent's value frequencies.
  - **ChargingBoul** (Shymanski, 2025), ANAC 2022 (ANL) runner-up: Boulware bidding in a widening random window, and
    re-proposing the best received bid.
  - **ExploitAgent** (Renting), ANAC 2023 (ANL) individual utility winner: Targets the own and the estimated opponent
    utilities on a quarter circle.
  - **DreamTeam109Agent**, ANAC 2022 (ANL) individual utility and social welfare winner: A hardliner offering among its
    top bids, which learns when to concede to each opponent from the previous failures.
  - **Agent007**, ANAC 2022 (ANL) social welfare runner-up: Offers the best of random bids, then composes its bid from
    the values which are good for both sides according to the offer frequencies.
  - **AntHeartAgent** (Lei et al.), ANAC 2023 (ANL) social welfare winner: MiCRO with larger concession steps near the
    deadline (MaCRO), which are enlarged after the failed negotiations with the same opponent.
  - **CBOMAgent** (Keskin et al., 2023): Algorithm 2 of the paper with `ConflictBasedOpponentModel` and the Hybrid
    target utility.
  - **KBAgent** (Oshrat et al., 2009): A general opponent model learned from a knowledge base (KB) of past sessions:
    the offer list sorted by QOValue and the acceptance thresholds via backward induction. Adapted to NegoLog: the KB
    is built from a 20-round agent tournament on the Human domains (`build_kb.py`), the offers are represented by
    their ranks to be used in any domain, and a single opponent type is estimated by `ClassicFrequencyOpponentModel`.
- **Performance**: Several agents are faster due to the cached and vectorized calculations, with identical outputs.
- **Reproducible randomness**: The private random generators of 14 agents (e.g., HardHeaded, AgentK, CUHKAgent,
  Nozomi, Yushu) were seeded by the operating system, so a seeded tournament could not reproduce their sessions.
  They are now seeded from the seeded Python generator (`random.Random(random.getrandbits(64))`); without a
  tournament seed, they are still random.
- **Faithful implementations**: The agents are revised according to their original papers and implementations.
  - **Rubick**: Uses the median as in the original implementation, resets the value candidates for each issue, and
    includes itself in the parties.
  - **HardHeaded**: Uses `ClassicFrequencyOpponentModel` as its learner; utility tolerance is fixed (0.01).
  - **NiceTitForTat**: Updates the estimated Nash point on each eligible turn via `BidSpace`.
  - **CUHKAgent**: Uses `CUHKOpponentModel`; the estimation of the remaining rounds is fixed.
  - **IAMhaggler**: The Gaussian process follows the IJCAI-2011 paper (36 time windows).
  - **SAGA**: The genetic algorithm bugs are fixed; it uses the real preferences (self-preference estimation is
    disabled).
  - **AgentBuyog**: Bilateral; the Kalai point is calculated via `BidSpace`, and `getDistance` subtracts the Kalai
    point. Its opponent model is extracted as `BuyogOpponentModel` (identical offers verified). The regression of the
    opponent's concession descends the gradient (it ascended before), and ignores the offer at t = 0, which made the
    leniency undefined (NaN) for the agent negotiating as AgentB.
  - **LuckyAgent2022**: Its opponent model is `GeniusWebFrequencyOpponentModel`.
- **Reservation value**: No built-in agent offers a bid below its reservation value. At the reservation value, the
  agents offer the reservation bid itself. The agents whose original strategies ignore the reservation value
  (e.g., offering the opponent's best bid) offer the reservation bid instead of such a bid
  (`nenv.utils.reservation_floor`). HardHeaded concedes to its reservation value instead of 0.585 when it is
  higher.
- **Learning agents**: With `learning: true`, the agents which learn across sessions in their competitions use the
  opponent name and their storage as in their original implementations; otherwise, they use the default strategy of
  their first negotiation with an opponent. DreamTeam109Agent and AntHeartAgent are new (see above).
  - **Rubick**: Saves the offers of each negotiation for its profile, as the persistent data of Genius, and takes the
    highest utility offered by the opponent in the matching previous negotiations as its acceptance limit (original
    Java implementation by Okan Tunalı). The parties are ordered by their turns.
  - **ChargingBoul**: Saves the Unique Bid Index and the Average Utility Index of each opponent, and classifies it as
    Boulwarish, Hardliner or Conceder in the next negotiation (Shymanski, 2025). The competition code never loaded the
    saved data and gave the utility to the opponent model instead of the best received bid; the paper is followed.
    It now keeps the ANL frequency opponent model for the concession to Boulwarish opponents.
  - **ExploitAgent**: Increases its concession parameter after an agreement and decreases it after a failure with the
    same opponent.
  - **LuckyAgent2022**: Adapts the parameters of its bidding strategy to the previous outcomes with the same opponent
    via the stop-learning multi-armed bandit (Ebrahimnezhad & Nassiri-Mofakham, 2022).
  - **AgentGG**: Uses the reservation ratio and the correct median.
  - **AgentKN**: `emax` follows the paper. The simulated annealing keeps the utility of the best bid instead of
    recalculating it in each step (identical results).
  - **Caduceus2015**: The Nash product is calculated via `BidSpace`. A division by zero (e.g., the vector of a bid
    with zero utility) gives NaN or infinity as in Java, instead of an error.
  - **MiCRO**, **Atlas3**, **RandomDance**: Index overflow, acceptance without a received bid and the bid copy bugs
    are fixed.
- **Internal modules**: The replaced helper modules `IAMhaggler/OpponentBid.py`, `IAMhaggler/Regression.py`,
  `Kawaii/NegotiatiInfo.py` and `LuckyAgent2022/OpponentModel.py` are removed.

#### Loggers

- **Vectorized utility calculation**: The utilities of all bids are calculated via matrix multiplication
  (`Preference.columns`, `vectorize(bid)`, `vectorized_bids`, `weight_vector` and `BidSpace.vectorized_utilities`).
  The Pareto frontier, Nash and Kalai points and the opponent model evaluation are calculated via NumPy, which speeds
  up the loggers significantly.
- **Multi-format logs**: `nenv.utils.LogTable` replaces `ExcelLog`. A log is a single table whose columns are
  *(Namespace, Column)* pairs, saved as CSV (default), CSV-Semicolon (separated by `;`), Parquet (fastest)
  or Excel (`log_format` option).
  - The default log files are `results.csv`, `results_backup.csv` and `sessions/*.csv` instead of the `.xlsx` files.
  - The Excel sheets are replaced by the namespaces; `to_data_frame(namespace)` and `merge(namespaces)` build data
    frames (e.g., a training data) from the logs.
  - The logger callbacks receive and return `LogRow` (`Dict[str, Dict[str, Any]]`, i.e., namespace → columns), and
    `on_tournament_end` receives the tournament log as a `LogTable`.
- **Logger dependencies**: `AbstractLogger.dependencies()` declares the loggers which must be called before the logger.
  Missing or circular dependencies raise an error before the tournament starts. `TournamentSummaryLogger`,
  `FinalGraphsLogger` and `DomainGraphsLogger` depend on `BidSpaceLogger`; `EstimatedMoveLogger` depends on
  `MoveAnalyzeLogger`.
- **New assessment metrics**: **Pearson** correlation is logged and plotted by the estimator loggers, and
  `calculate_error` also provides **SMAPE** (Symmetric Mean Absolute Percentage Error), which the built-in loggers do
  not log. `EstimatedParetoLogger` also logs the **estimated opposition** and **estimated balance score** of each
  opponent model, and `TournamentSummaryLogger` the median utility.
- **Statistical tests**: The new `StatisticalTestLogger` tests whether the differences between the agents are
  significant for individual utility, opponent utility, Nash distance, product score, social welfare, agreement rate
  and agreement time. The agents are paired on the same opponent, domain and side, and the crossed bootstrap
  (Owen, 2007) accounts for the dependencies across the domains and the opponents. The p-values of each reference
  agent are adjusted via the Holm correction. The results are saved as heatmaps (the reference agents as rows, the
  significant differences in bold) and an Excel file with the raw and adjusted p-values.
  - `EstimatorStatisticalTestLogger` compares the opponent models in the same way on the final RMSE, Spearman,
    Kendall-Tau and Pearson. The models are paired on the same session, and the agents, opponent agents and domains
    are resampled (Owen & Eckles, 2012). It requires `EstimatorOnlyFinalMetricLogger` or `EstimatorMetricLogger`;
    the latter is now a subclass of the former.
  - `DomainCorrelationLogger` tests whether the metrics of each agent (and of all agents) correlate with the domain
    size, number of issues, opposition and absolute balance score. The metrics are averaged in each domain, and the
    Spearman correlations are tested via the permutation test (exact for a few domains) with the Holm correction for
    each agent and metric.
  - `EstimatorDomainCorrelationLogger` analyzes the final metrics of the opponent models in the same way.
  - In all these loggers, the adjusted p-values below 0.01, 0.05 and 0.1 get three, two and one star in the heatmaps
    and the Excel files, and the significant ones are bold. Only the metrics in the logs are analyzed; e.g., the
    estimator loggers also analyze SMAPE if the opponent model namespaces have a `SMAPE` column.
- **Graphs**: The graph drawings are updated, the `plotly` drawing format works with plotly 7, and the plotted
  estimator means are truncated at the median cutoff.
- **Logging the Accept action**: Loggers can also log the *Accept* action into the session log via `on_accept`. The
  outcome callbacks are `on_agreement` and `on_failure` (formerly `on_accept` and `on_fail`), the results are
  *Agreement* and *Failure*, and `AbstractAgent.terminate` receives `is_accepted`.
- **Session data**: `load_session_log(row)`, `save_session_data(session, data)` and `load_session_data(row)` give
  access to the session logs and any session data in `on_tournament_end`. Since the loggers run in the worker
  processes, the session data must be saved via them instead of being kept in the logger.
- **Renamed log columns**: The columns of both agents follow the same `AgentA...` / `AgentB...` pattern.
  - `EstimatorMetricLogger`: `RMSE_A`, `SpearmanA` and `KendallTauA` → `AgentAEstimatedRMSE`,
    `AgentAEstimatedSpearman` and `AgentAEstimatedKendallTau` (also for B).
  - `EstimatedParetoLogger`: `PrecisionA` and `RecallA` → `AgentAEstimatedParetoPrecision` and
    `AgentAEstimatedParetoRecall` (also for B).
  - `EstimatedUtilityLogger`: `EstimatedSocialWelfareA`, `EstimatedProductScoreA` and `EstimatedOpponentUtilityA` →
    `AgentAEstimatedSocialWelfare`, `AgentAEstimatedProductScore` and `EstimatedAgentAUtility` (also for B).
  - `UtilityDistributionLogger`: The agent-specific columns (e.g., `MeanAgentUtilityA`) are replaced by
    `MeanUtility`, `MaxOpponentUtility`, etc.
  - `TournamentSummaryLogger`: `AcceptanceTime` is removed.
- **Fixes**: The per-round observations of the estimator loggers are kept separately for each opponent model, and
  `EstimatedParetoLogger` calculates precision as `TP / (TP + FP)` and recall as `TP / (TP + FN)`. When an agent
  never reaches an agreement, its acceptance time is missing (empty cell) in `TournamentSummaryLogger` and
  `FinalGraphsLogger` without runtime warnings, and the heatmap rows without any value are placed at the end.

#### Domain Generator

- **Modernized random domain generator**: `generate_random_domain(request)` replaces
  `domain_generator.domain_generator` and `domain_generator.domain_storage`. The generation request is a validated
  Pydantic model, `domain_generator.RequestModel` (an invalid or unknown field is refused before the generation), with
  the same keys in Python, the Web UI, the API and the domain bundles (e.g., `MinIssues`, `MaxValues`, `MaxSize`
  instead of `issue_size_range`, `value_size_range` and `domain_size_range`). The generation stops at the first domain
  satisfying the opposition and balance score constraints; each rejection slightly widens the violated range, as
  in the previous generator. Otherwise, `DomainGenerationError` (with the lowest error reached) is raised after
  `MaxSamples` samples (1000 by default).
- **Domain bundles**: `domain_generator.BundleModel` describes, and `generate_domain_bundle` generates, one domain for
  each combination of the given size, opposition, balance score and value utility ranges (`repeat` times each), named
  as `prefix1`, `prefix2`, ... (or `1`, `2`, ... without the optional `prefix`), continuing from the last number of
  the prefix in the catalog so the existing domains are kept, and placed into the optional `namespace`.
  It is given via a YAML file and/or CLI arguments (`python generate_domains.py domain_generator/bundle_example.yaml`)
  or Python (`generate_domain_bundle`). All fields have defaults, and the bundle is validated before
  any domain is generated (each range must be `[minimum, maximum]` in [0, 1]). A domain that does not
  satisfy its constraints is tried again with another seed (`max_try`, 3 by default; the k-th retry of the i-th domain
  gets `seed + i + k * N`), and it is skipped and reported after the last attempt.
- **Domains for other platforms**: The previous domain generator (1.0.2) could only write the domains for one other
  platform, Genius (`is_for_genius`: the GeniusWeb / ANL JSON profiles with `specials.json`). The domain generator
  now writes the domains for **Genius, GeniusWeb, NegMAS and NEGOTIATOR**:
  `generate_domains.py --platforms genius geniusweb negmas negotiator` generates a domain bundle in a temporary
  directory and converts each domain into `<output>/<platform>/<name>/` (`--output`, `converted_domains` by default);
  `negolog` also keeps the domains in the catalog. `convert_domains.py` converts the domains or namespaces of the
  catalog (e.g., the bundled ones). The formats:
  - **Genius**: XML domain template and additive utility spaces. Genius divides the evaluations of each issue by
    their maximum, so the issue weights are scaled to give the same utilities.
  - **GeniusWeb**: `LinearAdditiveUtilitySpace` JSON profiles with the reservation bid, and `specials.json` (size,
    opposition, Nash, Kalai, Pareto frontier) as in the ANL domains; `--geniusweb-value-key discreteutils` for NegMAS.
  - **NegMAS**: The Genius XML files, loaded by `negmas.inout.Scenario.load(folder)`.
  - **NEGOTIATOR**: Domain JSON, profile XML and a study configuration with the human and agent profiles
    (`--human-profile`).

  All of them give the same utilities and reservation values as NegoLog. Python API: `domain_generator.DomainConverter`
  (`convert_domain`, `generate_converted_bundle`).
- **Domain bundle in tournaments**: A tournament configuration can be given a `bundle` (a mapping or a path to a
  bundle YAML file, also via `--bundle`) instead of `domains`; exactly one of them is required. The domains of the
  bundle are generated when the tournament starts as the domains of the tournament. Without a `namespace`, they are
  placed into the namespace of the tournament name (the last folder of `result_dir`). `continue` and `replay` do not
  generate again; they use the domains of the previous run (`domains.xlsx` in the result directory).
- **Namespaces**: A domain can be placed into a namespace, i.e., `domains/<namespace>/domain<name>/`, with several
  levels (e.g., `A/B` is the `B` branch of `A`). The namespace is given via `CatalogManager.add(..., namespace=...)`,
  `RequestModel.namespace` (`Namespace`) or the `namespace` of a domain bundle; it is created if it does not exist, and
  removed when it has no domain anymore. The catalog has a nullable `Namespace` column (the older catalogs are read
  without namespaces), and `CatalogManager.namespaces()` lists the namespaces including their parents. The domain
  names are unique in all namespaces, and the catalog manager raises `NamespaceConflictError` when a domain name and a
  namespace (or its parent) are the same, so nothing is changed. `nenv.domain_folder` finds a domain in any namespace,
  so `domain_loader` and the sessions still use the domain name alone. A domain folder has `profileA.json`,
  `profileB.json` and `specs.json` (`bid_space.jpg` is optional), and a namespace may contain both domains and
  sub-namespaces.
- **Faster generation**: The bids of a domain structure are vectorized once and shared by its sampled profiles, so
  each of them is evaluated via matrix multiplication.
- **Reservation bid**: `ReservationProfileA` and `ReservationProfileB` of the request are optional target reservation
  values (default `None`). After the profiles are generated, the reservation bid of the domain is the common bid closest to them
  (`BidSpace.get_common_bid`); without both of them, the domain has no reservation bid. `generate_domain(...,
  reservation_bid=None)` takes a single reservation bid instead of `reservation_value_profile_a` and
  `reservation_value_profile_b`.
- **Domain catalog**: `domains/domains.xlsx` is renamed to `domains/catalog.xlsx`, and it is managed by
  `domain_generator.CatalogManager` (adding, listing and removing the domains together with their folders). The
  `NormalizedBalanceScore` column is removed, and the `AbsBalanceScore` column (absolute balance score) is added.
- **Domain measures**: The conflict level of NegMAS (Mohammad et al., 2021, doi:10.1007/978-3-030-69322-0_23) and the
  balance values of the MiCRO analysis with their distance to the Nash point (de Jonge, 2022,
  doi:10.24963/ijcai.2022/32) via `BidSpace.calculate_conflict_level`, `calculate_balance_values` and
  `calculate_balance_similarity`. The domain catalog (`ConflictLevel`, `BalanceValueA`, `BalanceValueB`,
  `BalanceSimilarity`), `specs.json` and the Web UI (domain list with filters, and bid space) report them for all
  bundled domains. They are only measured; the generator does not take them as constraints. Unlike NegMAS, which
  samples at most 10000 bid pairs, the conflict level counts all pairs, so it is deterministic.
- **Rounded profiles**: The issue weights and value utilities of the generated, created and edited domains are
  rounded to 4 decimal places (`Decimals` of the request), and the issue weights still sum to 1 exactly (largest
  remainder). The constraints are checked on the rounded profiles, so the saved domain satisfies them. The domain
  information in `specs.json` and the catalog (e.g., opposition, balance score, Nash point) is rounded to 4 decimal
  places. The previous generator rounded to 2 decimal places and adjusted the issue weights randomly until they summed
  to 1.
- **Settings file**: `domain_generator/config.yaml` holds the settings of all domains: the decimal places of the
  domain information, and the resolution and JPEG quality of the bid space image (previously, fixed in the code). The
  decimal places of the profiles are given per request (`Decimals`, e.g., in **Advanced** of the Web UI).
- **Atomic generation**: A failure keeps the previous domain.
- **Seed**: The generator uses its own random generator (`numpy.random.Generator`), so the global `random` and NumPy
  generators are not seeded or changed. The same seed generates the same profiles whatever the reservation values
  are.
- **Bid space image**: `bid_space.png` is replaced by `bid_space.jpg` (200 DPI, quality 90), about half the size. The
  reservation bid and the offers that both agents prefer to no agreement are shown, the Kalai point is a ring, so
  the Nash point is visible when they are the same bid, and the legend is below the plot.
- **Description**: `RequestModel.description` (`Description`) and `generate_domain(..., description=None)` save a
  description of the domain into `specs.json` and the last column of the catalog. The Web UI lists and searches it,
  and saving the edited profiles keeps it.
- **Generated domains**: 576 domains in `domains/` are generated for each combination of noise (with or without),
  size (small 100-1500, medium 2000-10000, large 10001-30000, extra-large > 30000 bids, targeting 40000-50000),
  opposition (low 0.0-0.2, medium 0.2-0.4, high 0.4-0.6) and absolute balance score (zero <= 0.001, low 0.03-0.1,
  medium 0.1-0.2, high >= 0.2), with three samples per combination. They are generated with the rounding rule (4
  decimal places). A sample of each combination has three reservation variants with the same profiles (equal, in
  favour of A, in favour of B). Their names encode these classes, e.g., `NoNoise_S_OppLow_BalZero_1_RvA`, and their
  descriptions explain them. They are grouped by size into the namespaces `Small`, `Medium`, `Large` and `XLarge`, and
  the domains without noise into `NoNoise/Small`, `NoNoise/Medium`, `NoNoise/Large` and `NoNoise/XLarge`; the domain
  names are kept. The domains user guide explains how to select domains for a benchmark (e.g., one sample of each
  combination, varying a single property, or the reservation variants of a sample).
- **Literature domains**: Besides the generated domains, 143 known domains of the ANAC competitions, other negotiation
  frameworks, human-agent negotiation studies and dialogue datasets are converted from their sources into the NegoLog
  format, and their opposition and balance score are measured via `BidSpace`; their descriptions cite the source and
  the adaptations. They are grouped into the namespaces `ANAC/<year>`, `Genius`, `GeniusWeb` and `Human` (with the
  sub-namespaces `CaSiNo`, `Craigslist`, `DealOrNoDeal`, `JobCandidate` and `NEGOTIATOR`); a `README.md` in each
  namespace lists its domains:
  - ANAC 2010 - 2013 (35 bilateral domains, e.g., `ANAC2011_Grocery`) and ANAC 2015 - 2016 (28 multilateral domains,
    first two profiles) from the Genius templates; a domain reused in later years is included once.
  - ANAC 2022 Automated Negotiation League (GeniusWeb): the 50 generated domains of the official example agent
    repository (`ANAC2022_Domain00` - `49`), which ANL 2023 uses, too.
  - Genius: Party (four profile pairs), Jobs, Thompson, Inheritance, Pie, AuctionWars (distributive and
    integrative); the Employer-Job Candidate domain of Lin et al. (2008) with its three agent types
    (`JobCandidate*`); the service-oriented negotiation domain of Faratin et al. (1998), discretized (`SON`).
  - GeniusWeb example domains Party, JapanTrip and Fitness.
  - Human-agent negotiation: `Holiday` of Doğru, Keskin & Aydoğan (ACM TiiS 2025), with the example human profile
    and the conflicting agent profile of the study, and Holiday A / B of NEGOTIATOR (Keskin et al., IJCAI 2024) with
    its example profiles.
  - Dialogue datasets: CaSiNo (four priority relations), Deal or No Deal (three frequent contexts),
    CraigslistBargain (a single-issue price scenario) and the Job Interview dataset of Yamaguchi et al. (EACL 2021,
    `JobInterview`, the profiles of a dialogue with the median opposition).
  - Reservation values: the reservation bid of a domain is the common bid closest to the original reservation values
    of the profiles (24 domains, e.g., ANAC 2012 - 2016 and GeniusWeb); if no bid is within 0.1 of them (e.g., the
    CaSiNo walk-away payoff), the domain has no reservation bid. Discount factors are not modelled; domains larger than
    200,000 bids and non-linear domains are not included.

#### Docs & UI

- **New logo**: A new NegoLog logo (light and dark variants) in the README, the documentation and the Web UI
  (navigation bar, home page and favicon).
- **Redesigned Web UI**: Built with [Vite](https://vite.dev/) instead of Create React App, with up-to-date libraries
  (React 19, Redux Toolkit, Bootstrap 5.3, React-Bootstrap and Bootstrap Icons). The built interface is bundled in
  `web_framework/`, so Node.js is needed only to change the interface.
  - New look: a new home page, a navigation bar, a step indicator for creating a tournament, card-based pages, sticky
    action bars and a light/dark theme (remembered by the browser).
  - Tournament creation: drag & drop lists with a filter and numbered order, automatic logger dependencies, and the
    pairing scheme, log format and parallel worker settings. The built-in components are listed by the server, and
    your own ones are checked before they are added.
  - Run & Monitor: *Continue* and *Replay* buttons, a summary of the selected configuration, and progress bars of the
    running tournaments.
  - Domains: a searchable domain table with multi-selection, profiles with utility bars, editing by clicking a value
    (incl. the reservation bid), and generating new domains with a domain as a template.
  - Namespaces: the domain table shows the namespace of each domain, and a searchable namespace tree next to it
    filters the domains; in the tournament creation, checking a namespace selects all its domains. The generator and
    the manual domain pages have an optional namespace field, and the Web API accepts it (`Namespace` of
    `/api/domains/generate`, `namespace` of `POST /api/domains`).
  - Domain bundles: the *Generate bundle* page generates a domain bundle with a row for each size and range, shows
    the number of domains before the generation, and reports the skipped domains (`POST /api/domains/bundle`).
    In the tournament creation, a domain bundle can be added instead of the domains (when no domain is selected), so
    its domains are generated when the tournament starts; the *Domains* step shows it to edit or remove it.
- **Auto-generated help tips**: The *?* icons explain the configuration fields, the domain measures, the table
  columns and the run modes. The help tips of the agents, opponent models, loggers and pairing schemes are the first
  paragraphs of their class docstrings (served by the API), so your own components get their help tips without
  changing the interface. The first docstring paragraphs of the built-in components are rewritten as short,
  self-contained summaries.
- **New documentation**: Rewritten documentation (<https://aniltrue.github.io/NegoLog/>):
  - **Getting started**: Installation, quickstart and core concepts.
  - **User guides**: Tournament configuration, results & logs, built-in components, domains (incl. the bundled
    domains and selecting domains for a benchmark) and Web UI.
  - **Tutorials**: Your first agent, using an opponent model in an agent, learning across sessions, your first
    opponent model, your first logger, custom pairing schemes, analyzing the logs (incl. replay), generating domains,
    and running NegoLog from Python.
  - **API reference** of `nenv`, the built-in agents and opponent models, and the domain generator, generated from the
    docstrings.
  - Troubleshooting, citation and this changelog.
- **Optional sources**: The sources of the Web UI (`frontend/`) and the documentation (`docs_src/`) are kept in
  separate public repositories ([NegoLog-frontend](https://github.com/aniltrue/NegoLog-frontend), [NegoLog-docs](https://github.com/aniltrue/NegoLog-docs)), linked as
  optional Git submodules that are not downloaded by default; the built files stay in `web_framework/` and `docs/`.
  Download them with `git submodule update --init --checkout frontend docs_src`. The Web UI source has its own tests
  (Vitest), AI guidance (`AGENTS.md`, skill `negolog-frontend`) and a guide for public or shared hosting
  (`DEPLOYMENT.md`).
- **Resource-based Web API**: The server is the `api` package (`app.py` only starts it). The endpoints are
  resource-based under `/api` (e.g., `GET /api/agents`, `POST /api/tournaments`, `PUT /api/domains/<name>`) instead
  of `/fetch/*`, `/check/*`, `/create/*`, `/remove/*`, `/start/tournament`, `/edit/domain` and `/open/folder`. Each
  request and response is validated by a Pydantic schema (`api/schemas`); invalid requests are rejected with status
  400 and a readable message.
- **Tests**: A test suite (`pytest`) and GitHub workflows.
- **README**: Updated README, and fixed docstring formatting of several agents and `nenv` modules for the API
  reference.

#### Others

- **Modern Python**: Python 3.11, 3.12 and 3.13 are supported (3.12 is recommended); Python 3.10 is no longer
  supported. The dependencies are updated (e.g., NumPy 2, pandas 3, plotly 7).
- **Installation**: `pyproject.toml` with `dev` and `docs` extras, and install scripts (`install.sh`, `install.ps1`)
  which create a virtual environment. `requirements.txt` mirrors the runtime dependencies.
- **Quickstart configuration**: `tournament_configurations/quickstart.yaml` is a small tournament to check the
  installation.
- **Preference copies**: `EditablePreference.copy()` (and `EstimatedPreference.copy()`) copies the weights and shares
  the bids.
- **Result directory**: If `clean_result_dir` is `false` and the result directory is not empty, the user is asked to
  confirm.
- **AI-assisted development**: Guidance for AI coding assistants. See `.agents/README.md`.
  - `AGENTS.md` (imported by `CLAUDE.md`): behavior rules, repository map, commands and the rules for tests and the
    knowledge graph after changes.
  - Seven skills in the Agent Skills format (`.agents/skills/`, linked from `.claude/skills` for Claude Code):
    `negolog` (protocol, API, technique -> component map, literature map, research protocol, domains),
    `negolog-agent` (incl. knowledge base, RL, repeated negotiation and LLM-based agents), `negolog-opponent-model`
    (incl. priors, behavior models and tuning on collected data), `negolog-logger` (incl. data collection and
    replay-safe loggers), `negolog-experiment` (experiment types, opponent suites, statistics), `negolog-graph` and
    `negolog-core` (core development: style, test-first development, test map, example extensions).
  - Tested templates with pytest test templates (agent, opponent model, metric and dataset loggers), a tabular
    Q-learning example (`negolog-agent/examples/rlboa/`) and helper scripts (`catalog.py`, `quick_run.py`,
    `summarize.py`, `compare.py`).
  - A NegoLog knowledge graph (`.agents/graph/`): code graph + techniques, papers and opponent model usage of the
    components, rebuilt with `python .agents/graph/build_graph.py`.

### Removed

- `nenv.utils.ExcelLog` (replaced by `LogTable`), `nenv.SessionLogs` (replaced by `SessionReplay`) and
  `nenv.utils.TypeCheck`.
- `EditablePreference.set_reservation_value` and the `reservationValue` field of the profile JSON files (replaced by
  the reservation bid).
- `BidSpace.calculate_normalized_balance_score` and the `NormalizedBalanceScore` column of the domain catalog.
- The previous random domain generator (`domain_generator.domain_generator` and `domain_generator.domain_storage`),
  replaced by `generate_random_domain` and `CatalogManager`.
- The previous Web API endpoints (replaced by `/api`).
- Python 3.10 support.

### Fixed

- Errors raised in the agent callbacks (including `initiate`) are reported as `Error` outcome.
- Several Web UI and domain management bugs (e.g., manual domain generation, custom ports, missing opponent models
  in the tournament creation, showing a domain on case-sensitive file systems).

### Migrating from 1.0.2

1. Recreate your environment with Python 3.12: `./install.sh --recreate` (or `.\install.ps1 -Recreate`).
2. Run `python run.py tournament_configurations/quickstart.yaml` to check the installation.
3. Add `log_format: Excel` to your configuration if your analysis reads the Excel logs; otherwise, read the logs via
   `LogTable.load(path, log_format)`. Use the renamed log columns.
4. Custom loggers: Return `LogRow` dictionaries (`{"Namespace": {"Column": value}}`), read the tournament log via
   `tournament_logs.to_data_frame("TournamentResults")`, declare the required loggers in `dependencies()`, and save
   the session data via `save_session_data`.
5. Custom opponent models: Construct them with a single reference preference, and unpack five values from
   `calculate_error`. Import the built-in models from `opponent_models` and `EstimatedPreference` from `nenv`.
6. Profiles: Replace `reservationValue` with an optional `reservationBid` (the same issue-value dictionary in both
   profiles of a domain). Without a reservation bid, the reservation value is 0. Replace
   `EditablePreference.set_reservation_value(value)` with `set_reservation_bid(bid)`.
7. Domains: The previous bundled domains (`0` - `61`, `BalancedHighOpp`, etc.) are removed. Copy them from 1.0.2 if
   your experiments need them, or replace their names in your configurations with the new domains.
8. Agents which use the opponent name in `initiate` or `terminate`: Enable `learning` in the configuration;
   otherwise, the opponent name is `None`. Save the data to keep between the sessions into `self.storage_dir`.
9. Do not mix the results of 1.0.2 and 2.0 in the same comparison.

## [1.0.2] - 2025-01-31

- Agent updates, macOS bug fixes and up-to-date MiCRO agent.

## [1.0.0] - 2024-02-27

- First release of NegoLog, presented in IJCAI 2024 Demo Track.
