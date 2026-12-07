# Who already solved it? Technique -> built-in components

Use this map before designing anything new. Read the cited file and its class docstring (full reference via
`python .agents/skills/negolog/scripts/catalog.py --full <Class>`) and point the user to it. Paths are relative to the
repository root. Rankings are given only where the docstring/reference states them; otherwise check the reference.

## Agents by bidding strategy (BOA: B)

| Technique | Built-in examples | Notes |
| --- | --- | --- |
| Time-dependent concession `u(t) = 1 - (1-m) t^(1/e)` (Boulware e<1, Conceder e>1) | `agents/boulware`, `agents/conceder`, `agents/LinearAgent`, `ChargingBoul`, `Kawaii`, `ParsCat`, `Rubick` | Faratin et al. 1998. Strong, simple baselines; most successful ANAC agents concede late (Boulware-like). |
| Hardliner / nearly no concession | `HardHeaded` (ANAC 2011 winner), `DreamTeam109Agent` (ANL 2022 winner), `YXAgent` (fixed 0.8), `Gahboninho`, `AgentLG` | High individual utility vs. conceders, many failures vs. other hardliners. Low agreement rates with short (human-like) deadlines. |
| Behavior-based / tit-for-tat (reciprocate the opponent's concession) | `NiceTitForTat`, `HybridAgent` (TfT window + time), `MICROAgent`, `AntHeartAgent` (MiCRO + MaCRO), `Nozomi` | Baarslag 2013 (NiceTfT), de Jonge 2022 (MiCRO: concede one bid only when the opponent offers a new bid). Robust and exploitation-resistant. |
| Adaptive concession from the estimated opponent concession | `AgentK` (mean+deviation of received utilities), `Yushu`, `CUHKAgent` (ANAC 2012 winner), `AgentKN`, `Gahboninho` (opponent "noise"), `Atlas3` (ESS lower limit), `IAMhaggler` (Gaussian process), `AgentBuyog` (concession regression -> Kalai) | Opponent *strategy* modeling, the "time-series" family. |
| Time-series prediction of opponent utility | `IAMhaggler` (GP regression over time windows), `AgentBuyog` (regression of concession), `RegressionCOMBOpponentModel` (trend of bid utilities) | See literature.md, "Data-driven / time series". |
| Nash / Kalai-seeking bid selection with an opponent model | `NiceTitForTat` (estimated Nash), `Caduceus2015` (around estimated Nash), `HybridAgentWithOppModel` (max estimated Nash product in a window), `CBOMAgent` (product of utilities), `AgentBuyog` (Kalai) | Use `BidSpace(self.preference, model.preference)`. |
| Iso-utility trade-off (best bid for the opponent among bids with ~same own utility) | `HardHeaded`, `CUHKAgent`, `ExploitAgent`, `AgentKN`, `Atlas3`, `RandomDance`, `Rubick`, `Agent007` | Cheapest way to get closer to the Pareto frontier. |
| Stochastic / pattern switching (hard to exploit) | `PonPokoAgent` (5 patterns), `RandomDance`, `ChargingBoul` (growing random window), `Agent007` (random until 0.7) | |
| Search in large bid spaces | `AgentKN` (simulated annealing), `Kawaii` (SA), `Atlas3` (relative-utility search), `SAGAAgent` (GA) | `Preference.bids` is exhaustive; for big domains, use `get_bids_at_range` windows. |
| Meta-agent (portfolio of experts, voting) | `Caduceus` (experts: ParsAgent, RandomDance, Kawaii, Atlas3, Caduceus2015) | Güneş, Arditi & Aydoğan 2017 (incremental portfolio / crossover); ANAC 2016 individual utility winner. |
| Learning across sessions (repeated negotiation) | `ChargingBoul`, `ExploitAgent` (ANL 2023 winner), `LuckyAgent2022` (stop-learning bandit), `DreamTeam109Agent`, `AntHeartAgent`, `Rubick` | Load in `initiate`, save in `terminate`, guard `storage_dir is None`. |
| Knowledge base from past sessions of others (data-driven) | `KBAgent` (KDE over past sessions; `agents/KBAgent/kb.json`) | Human-agent setting, 20-round KB. |
| Human-agent negotiation | `KBAgent`, `HybridAgent`, `CBOMAgent`, Boulware/Conceder (Vahidov 2017 concession schedules) | Use `domains/Human` and short deadlines (~20 rounds). |
| Self-preference uncertainty | `AgentGG`, `AhBuNeAgent` (ANAC 2020 winner), `SAGAAgent` | Originally for preference elicitation leagues; NegoLog gives full preferences. |

## Agents by acceptance strategy (BOA: A)

| Condition | Examples |
| --- | --- |
| AC_next: accept if `u(received) >= u(my next bid)` | Boulware, Conceder, Linear, Hybrid, ChargingBoul, AntHeart |
| AC_const: accept above a fixed threshold | YXAgent, DreamTeam109Agent |
| AC_time / end-game acceptance | Agent007 (any after 0.97), DreamTeam109 (last round after failures), ParsCat (piecewise) |
| Best-received-bid at the end | AgentLG, Gahboninho, Yushu, CUHKAgent, ChargingBoul |
| Probabilistic acceptance | AgentK |
| Combination (AC_combi: AC_next, then after time T accept if at least the best offer in a recent window) | Not built in as such; Baarslag et al. 2014 (see literature.md) report it beats single conditions |

## Opponent models (BOA: O)

| Family | Models | Use when |
| --- | --- | --- |
| Frequency (issue weights from unchanged values, values from counts) | `ClassicFrequencyOpponentModel` (HardHeaded), `SmithFrequencyOpponentModel`, `CUHKOpponentModel`, `GeniusWebFrequencyOpponentModel`, `ANLFrequencyOpponentModel`, `BuyogOpponentModel`, `GahboninhoOpponentModel` | Default choice: cheap, scales to XL domains, accurate against agents that concede on unimportant issues first. |
| Windowed frequency | `WindowedFrequencyOpponentModel` (Tunali 2017) | Noisy/stochastic opponents; needs enough offers per window. |
| Bayesian (hypothesis space) | `BayesianOpponentModel` (Hindriks & Tykhonov 2008) | Few offers; small domains. Expensive. |
| Scalable Bayesian, concession-driven | `StepwiseCOMBOpponentModel`, `ExpectationCOMBOpponentModel`, `RegressionCOMBOpponentModel` (Chang & Fujita 2024) | Larger domains; opponent concedes over time. |
| Ordering / conflict-based | `ConflictBasedOpponentModel` (CBOM, Keskin 2023) | Human-agent, short negotiations, rankings matter more than exact utilities. |

## Loggers (analysis)

| Need | Logger |
| --- | --- |
| Nash/Kalai distance per session | `BidSpaceLogger` (dependency of several others) |
| Per-agent summary table | `TournamentSummaryLogger` (`summary.xlsx`) |
| Agent-vs-agent heatmaps | `FinalGraphsLogger`, `DomainGraphsLogger` |
| Significance between agents | `StatisticalTestLogger` (crossed bootstrap + Holm) |
| Effect of domain properties | `DomainCorrelationLogger`, `EstimatorDomainCorrelationLogger` |
| Move/behavior analysis (DANS) | `MoveAnalyzeLogger`, `EstimatedMoveLogger` |
| Offer utility distributions | `UtilityDistributionLogger` |
| Opponent model accuracy | `EstimatorOnlyFinalMetricLogger` (cheap), `EstimatorMetricLogger` (per round), `EstimatorStatisticalTestLogger`, `EstimatedParetoLogger`, `EstimatedBidSpaceLogger`, `EstimatedUtilityLogger` |
