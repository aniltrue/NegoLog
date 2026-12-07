# Graph Report - NegoLogV2  (2026-12-06)

## Corpus Check
- 155 files · ~97,102 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 5 file(s) not represented in the graph (top: (none) 3, .bib 1, .cff 1)

## Summary
- 2202 nodes · 5054 edges · 127 communities (26 shown, 101 thin omitted)
- Extraction: 94% EXTRACTED · 6% INFERRED · 0% AMBIGUOUS · INFERRED: 324 edges (avg confidence: 0.89)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- numpy
- NiceTitForTat
- tournament_graphs.py
- Bid
- AbstractLogger
- AgentGG
- Caduceus2015
- LogTable
- TournamentConfig
- Session
- SimilarityMap
- domain_generator/__init__.py
- agents/__init__.py
- FinalGraphsLogger
- BidChooser
- domain_generator/__init__.py
- CatalogManager
- CUHKAgent
- RandomDance
- Rubick
- ProcessManager.py
- NegotiatingInfo
- OppSimilarityMap
- IssueManager
- Nozomi
- ParsAgent
- AbstractPairingScheme
- Issue
- KillableThread
- TournamentConfig.py
- .load
- LuckyAgent2022
- utils/__init__.py
- BidSpace
- .normal_distribution
- DomainConverter.py
- .on_tournament_end
- AbstractAgent
- typing
- Preference
- AgentKN
- HybridAgent
- ChargingBoul
- Tournament
- SimpleLinearOrdering
- negotiatingInfo
- Yushu
- BundleModel
- TournamentProcessMonitor
- negotiatingInfo
- AhBuNeAgent
- AntHeartAgent
- HardHeaded
- IAMhaggler
- BayesianOpponentModel
- OppSimpleLinearOrderding
- DreamTeam109Agent
- KBAgent
- WorkerPool
- Agent007
- ConflictBasedOpponentModel
- count_inversions
- GeneticAlgorithm
- YXAgent
- bundle_example.yaml
- UtilityDistributionLogger
- ProcessManager.py
- HybridAgentWithOppModel
- build_kb.py
- EstimatedMoveLogger
- AgentK
- SAGAAgent
- TournamentConfig.py
- ExploitAgent
- Session
- .analyze_moves
- GahboninhoOpponentModel
- install.sh script
- strategy
- Accept
- .__init__
- EstimatorMetricLogger
- KLH.py
- CntBySender
- MICROAgent
- IssueIterator
- BoulwareAgent
- Action
- LinearAgent
- reservation_floor
- SessionReplay
- open_folder
- .update_issues
- EstimatorStatisticalTestLogger
- install.ps1
- generate_profile
- .__init__
- WorkerPool
- DomainGenerationError
- negolog
- CUHKOpponentModel
- ProcessManager

## God Nodes (most connected - your core abstractions)
1. `Bid` - 267 edges
2. `Preference` - 111 edges
3. `Action` - 66 edges
4. `Session` - 57 edges
5. `AbstractLogger` - 55 edges
6. `LogTable` - 52 edges
7. `BidSpace` - 51 edges
8. `Issue` - 44 edges
9. `BidPoint` - 42 edges
10. `AbstractOpponentModel` - 41 edges

## Surprising Connections (you probably didn't know these)
- `AbstractCOMBOpponentModel` --uses--> `EstimatedPreference`  [INFERRED]
  opponent_models/AbstractCOMBOpponentModel.py → nenv/EstimatedPreference.py
- `BayesianOpponentModel` --uses--> `EstimatedPreference`  [INFERRED]
  opponent_models/BayesianOpponentModel.py → nenv/EstimatedPreference.py
- `CUHKOpponentModel` --uses--> `EstimatedPreference`  [INFERRED]
  opponent_models/CUHKOpponentModel.py → nenv/EstimatedPreference.py
- `WindowedFrequencyOpponentModel` --uses--> `Bid`  [INFERRED]
  opponent_models/WindowedFrequencyOpponentModel.py → nenv/Bid.py
- `WindowedFrequencyOpponentModel` --uses--> `Preference`  [INFERRED]
  opponent_models/WindowedFrequencyOpponentModel.py → nenv/Preference.py

## Import Cycles
- None detected.

## Communities (127 total, 101 thin omitted)

### Community 1 - "NiceTitForTat"
Cohesion: 0.06
Nodes (7): AgentBuyog, OpponentInfo, Regression, BidDetails, BidHistory, NiceTitForTat, ParsCatAgent

### Community 2 - "tournament_graphs.py"
Cohesion: 0.11
Nodes (16): draw_heatmap(), draw_heatmap_matplotlib(), draw_heatmap_plotly(), draw_line(), draw_line_matplotlib(), draw_line_plotly(), draw_significance_heatmap(), draw_significance_heatmap_matplotlib() (+8 more)

### Community 4 - "AbstractLogger"
Cohesion: 0.13
Nodes (6): AbstractLogger, BidSpaceLogger, EstimatedBidSpaceLogger, FinalGraphsLogger, StatisticalTestLogger, TournamentSummaryLogger

### Community 5 - "AgentGG"
Cohesion: 0.06
Nodes (3): AgentGG, ImpMap, ImpUnit

### Community 6 - "Caduceus2015"
Cohesion: 0.07
Nodes (16): Caduceus2015, CounterOfferGenerator, NashProductCalculator, BidRecord, Opponent, SaneUtilitySpace, add(), calculateUnitVector() (+8 more)

### Community 11 - "domain_generator/__init__.py"
Cohesion: 0.09
Nodes (12): generate_domain(), generate_random_domain(), constraint_error(), sample_profiles(), RequestModel, draw_bid_space(), reservation_content(), round_metric() (+4 more)

### Community 14 - "BidChooser"
Cohesion: 0.10
Nodes (3): AgentLG, BidChooser, OpponentBids

### Community 15 - "domain_generator/__init__.py"
Cohesion: 0.13
Nodes (4): NamespaceConflictError, load_domain_bundle(), GeneratorConfig, load_generator_config()

### Community 17 - "CUHKAgent"
Cohesion: 0.12
Nodes (3): CUHKAgent, OpponentBidHistory, OwnBidHistory

### Community 18 - "RandomDance"
Cohesion: 0.10
Nodes (4): IssueData, PlayerData, PlayerDataLib, RandomDance

### Community 22 - "NegotiatingInfo"
Cohesion: 0.12
Nodes (4): BidSearch, Kawaii, NegotiatingInfo, Strategy

### Community 26 - "ParsAgent"
Cohesion: 0.14
Nodes (3): BidUtility, OpponentPreferences, ParsAgent

### Community 27 - "AbstractPairingScheme"
Cohesion: 0.25
Nodes (3): AbstractPairingScheme, OneVsAll, RoundRobin

### Community 30 - "TournamentConfig.py"
Cohesion: 0.16
Nodes (5): load_agent_class(), load_class(), load_estimator_class(), load_logger_class(), load_pairing_scheme_class()

### Community 34 - "BidSpace"
Cohesion: 0.06
Nodes (4): BidPoint, BidSpace, EstimatedParetoLogger, domain_loader()

### Community 35 - ".normal_distribution"
Cohesion: 0.09
Nodes (4): AbstractCOMBOpponentModel, ExpectationCOMBOpponentModel, RegressionCOMBOpponentModel, StepwiseCOMBOpponentModel

### Community 36 - "DomainConverter.py"
Cohesion: 0.18
Nodes (8): convert_domain(), generate_converted_bundle(), read_domain(), reservation_value(), to_genius(), to_geniusweb(), to_negotiator(), write_xml()

### Community 43 - "AgentKN"
Cohesion: 0.16
Nodes (3): AgentKN, bidSearch, strategy

### Community 70 - "bundle_example.yaml"
Cohesion: 0.11
Nodes (17): balance_ranges, max_try, namespace, opposition_ranges, prefix, repeat, seed, settings (+9 more)

### Community 80 - "TournamentConfig.py"
Cohesion: 0.27
Nodes (4): domain_folder(), is_domain_folder(), domain_identifiers(), load_tournament_config()

### Community 83 - ".analyze_moves"
Cohesion: 0.16
Nodes (5): MoveAnalyzeLogger, calculate_awareness(), calculate_behavior_sensitivity(), calculate_move_correlation(), get_move_distribution()

### Community 85 - "install.sh script"
Cohesion: 0.47
Nodes (9): as_root(), fail(), install_python(), missing_python_help(), py_version(), install.sh script, find_python(), step() (+1 more)

### Community 97 - "Action"
Cohesion: 0.15
Nodes (3): ConcederAgent, Action, reservation_floor()

### Community 104 - "EstimatorStatisticalTestLogger"
Cohesion: 0.13
Nodes (3): DomainCorrelationLogger, EstimatorDomainCorrelationLogger, EstimatorStatisticalTestLogger

### Community 114 - "generate_profile"
Cohesion: 0.25
Nodes (5): generate_profile(), issue_weight(), get_n_digit_float(), get_name(), normalize()

### Community 115 - ".__init__"
Cohesion: 0.08
Nodes (5): ANLFrequencyOpponentModel, ClassicFrequencyOpponentModel, GeniusWebFrequencyOpponentModel, SmithFrequencyOpponentModel, IssueEstimator

## Knowledge Gaps
- **1 isolated node(s):** `negolog`
  These have ≤1 connection - possible missing edges. (Counts symbols only; 865 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **101 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Bid` connect `Bid` to `numpy`, `NiceTitForTat`, `AgentGG`, `Caduceus2015`, `Session`, `agents/__init__.py`, `BidChooser`, `CUHKAgent`, `RandomDance`, `Rubick`, `NegotiatingInfo`, `IssueManager`, `Nozomi`, `ParsAgent`, `Issue`, `LuckyAgent2022`, `utils/__init__.py`, `BidSpace`, `.normal_distribution`, `AbstractAgent`, `Preference`, `AgentKN`, `HybridAgent`, `ChargingBoul`, `SimpleLinearOrdering`, `.makeAnOffer`, `negotiatingInfo`, `Yushu`, `negotiatingInfo`, `AhBuNeAgent`, `AntHeartAgent`, `HardHeaded`, `IAMhaggler`, `.__init__`, `.vectorized_utilities`, `BayesianOpponentModel`, `OppSimpleLinearOrderding`, `DreamTeam109Agent`, `KBAgent`, `Agent007`, `ConflictBasedOpponentModel`, `YXAgent`, `HybridAgentWithOppModel`, `EstimatedMoveLogger`, `AgentK`, `SAGAAgent`, `.copy`, `ExploitAgent`, `Session`, `GahboninhoOpponentModel`, `strategy`, `.getBetweenBid`, `Random`, `.__init__`, `EstimatorMetricLogger`, `CntBySender`, `MICROAgent`, `IssueIterator`, `BoulwareAgent`, `Action`, `LinearAgent`, `reservation_floor`, `.make_bid`, `SessionReplay`, `.update_issues`, `.generateBid`, `.__eq__`, `.__hash__`, `.__repr__`, `.__str__`, `.__init__`, `CUHKOpponentModel`?**
  _High betweenness centrality (0.364) - this node is a cross-community bridge._
- **Are the 18 inferred relationships involving `Bid` (e.g. with `Action` and `AbstractAgent`) actually correct?**
  _`Bid` has 18 INFERRED edges - model-reasoned connections that need verification._
- **What connects `negolog` to the rest of the system?**
  _1 weakly-connected nodes found - possible missing edges._
- **Should `numpy` be split into smaller, more focused modules?**
  _Cohesion score 0.13205128205128205 - nodes in this community are weakly interconnected._
- **Why does `Preference` connect `Preference` to `numpy`, `NiceTitForTat`, `Bid`, `AgentGG`, `Caduceus2015`, `SimilarityMap`, `domain_generator/__init__.py`, `agents/__init__.py`, `BidChooser`, `CUHKAgent`, `RandomDance`, `NegotiatingInfo`, `OppSimilarityMap`, `Issue`, `utils/__init__.py`, `BidSpace`, `.normal_distribution`, `AbstractAgent`, `AgentKN`, `Tournament`, `SimpleLinearOrdering`, `negotiatingInfo`, `negotiatingInfo`, `HardHeaded`, `.__init__`, `.vectorized_utilities`, `BayesianOpponentModel`, `ConflictBasedOpponentModel`, `GeneticAlgorithm`, `GahboninhoOpponentModel`, `strategy`, `Random`, `.__init__`, `.update_issues`, `.__init__`, `CUHKOpponentModel`?**
  _High betweenness centrality (0.086) - this node is a cross-community bridge._
- **Are the 16 inferred relationships involving `Preference` (e.g. with `AbstractAgent` and `EstimatedPreference`) actually correct?**
  _`Preference` has 16 INFERRED edges - model-reasoned connections that need verification._
- **Should `NiceTitForTat` be split into smaller, more focused modules?**
  _Cohesion score 0.05548654244306418 - nodes in this community are weakly interconnected._