# Graph Report - NegoLogV2  (2026-12-08)

## Corpus Check
- 156 files · ~99,505 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 6 file(s) not represented in the graph (top: (none) 4, .bib 1, .cff 1)

## Summary
- 2241 nodes · 5109 edges · 127 communities (27 shown, 100 thin omitted)
- Extraction: 94% EXTRACTED · 6% INFERRED · 0% AMBIGUOUS · INFERRED: 310 edges (avg confidence: 0.89)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `ab516e98`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- EstimatedPreference
- NiceTitForTat
- tournament_graphs.py
- Bid
- AbstractLogger
- AgentGG
- Caduceus2015
- TournamentConfig
- Session
- SimilarityMap
- domain_generator/__init__.py
- AgentBuyog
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
- Tournament.py
- BidSpace
- .normal_distribution
- DomainConverter.py
- LogTable
- AbstractAgent
- SimilarityMap.py
- BidDetails
- AgentKN
- HybridAgent
- ChargingBoul
- Tournament
- bidSearch
- Regression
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
- OpponentInfo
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
- HybridAgentWithOppModel
- build_kb.py
- EstimatedMoveLogger
- AgentK
- SAGAAgent
- TournamentConfig.py
- ExploitAgent
- .analyze_moves
- GahboninhoOpponentModel
- install.sh script
- strategy
- ParsCatAgent
- KLH.py
- BuyogOpponentModel
- MICROAgent
- IssueIterator
- BoulwareAgent
- Action
- LinearAgent
- reservation_floor
- OppSimilarityMap.py
- SessionManager
- .update_issues
- EstimatedUtilityLogger
- ConcederAgent
- install.ps1
- generate_profile
- .__init__
- negolog
- BidPoint
- CatalogManager.py

## God Nodes (most connected - your core abstractions)
1. `Bid` - 271 edges
2. `Preference` - 110 edges
3. `Action` - 66 edges
4. `Session` - 57 edges
5. `AbstractLogger` - 55 edges
6. `LogTable` - 52 edges
7. `BidSpace` - 50 edges
8. `Issue` - 46 edges
9. `BidPoint` - 42 edges
10. `AbstractOpponentModel` - 41 edges

## Surprising Connections (you probably didn't know these)
- `AgentBuyog` --uses--> `BidSpace`  [INFERRED]
  agents/AgentBuyog/AgentBuyog.py → nenv/BidSpace.py
- `OpponentInfo` --uses--> `BuyogOpponentModel`  [INFERRED]
  agents/AgentBuyog/OpponentInfo.py → opponent_models/BuyogOpponentModel.py
- `AbstractCOMBOpponentModel` --uses--> `EstimatedPreference`  [INFERRED]
  opponent_models/AbstractCOMBOpponentModel.py → nenv/EstimatedPreference.py
- `BayesianOpponentModel` --uses--> `EstimatedPreference`  [INFERRED]
  opponent_models/BayesianOpponentModel.py → nenv/EstimatedPreference.py
- `WindowedFrequencyOpponentModel` --uses--> `Bid`  [INFERRED]
  opponent_models/WindowedFrequencyOpponentModel.py → nenv/Bid.py

## Import Cycles
- None detected.

## Communities (127 total, 100 thin omitted)

### Community 0 - "EstimatedPreference"
Cohesion: 0.08
Nodes (3): EditablePreference, EstimatedPreference, CUHKOpponentModel

### Community 2 - "tournament_graphs.py"
Cohesion: 0.05
Nodes (17): DomainCorrelationLogger, draw_heatmap(), draw_heatmap_matplotlib(), draw_heatmap_plotly(), draw_line(), draw_line_matplotlib(), draw_line_plotly(), draw_significance_heatmap() (+9 more)

### Community 4 - "AbstractLogger"
Cohesion: 0.11
Nodes (10): AbstractLogger, BidSpaceLogger, DomainGraphsLogger, EstimatedBidSpaceLogger, EstimatorDomainCorrelationLogger, EstimatorOnlyFinalMetricLogger, EstimatorStatisticalTestLogger, FinalGraphsLogger (+2 more)

### Community 5 - "AgentGG"
Cohesion: 0.06
Nodes (3): AgentGG, ImpMap, ImpUnit

### Community 6 - "Caduceus2015"
Cohesion: 0.07
Nodes (16): Caduceus2015, CounterOfferGenerator, NashProductCalculator, BidRecord, Opponent, SaneUtilitySpace, add(), calculateUnitVector() (+8 more)

### Community 11 - "domain_generator/__init__.py"
Cohesion: 0.12
Nodes (11): generate_domain(), generate_random_domain(), constraint_error(), sample_profiles(), RequestModel, draw_bid_space(), reservation_content(), round_metric() (+3 more)

### Community 14 - "BidChooser"
Cohesion: 0.10
Nodes (3): AgentLG, BidChooser, OpponentBids

### Community 17 - "CUHKAgent"
Cohesion: 0.11
Nodes (3): CUHKAgent, OpponentBidHistory, OwnBidHistory

### Community 18 - "RandomDance"
Cohesion: 0.10
Nodes (4): IssueData, PlayerData, PlayerDataLib, RandomDance

### Community 22 - "NegotiatingInfo"
Cohesion: 0.11
Nodes (4): BidSearch, Kawaii, NegotiatingInfo, Strategy

### Community 26 - "ParsAgent"
Cohesion: 0.14
Nodes (3): BidUtility, OpponentPreferences, ParsAgent

### Community 27 - "AbstractPairingScheme"
Cohesion: 0.25
Nodes (3): AbstractPairingScheme, OneVsAll, RoundRobin

### Community 28 - "Issue"
Cohesion: 0.08
Nodes (3): Issue, AbstractOpponentModel, ClassicFrequencyOpponentModel

### Community 30 - "TournamentConfig.py"
Cohesion: 0.16
Nodes (5): load_agent_class(), load_class(), load_estimator_class(), load_logger_class(), load_pairing_scheme_class()

### Community 35 - ".normal_distribution"
Cohesion: 0.09
Nodes (4): AbstractCOMBOpponentModel, ExpectationCOMBOpponentModel, RegressionCOMBOpponentModel, StepwiseCOMBOpponentModel

### Community 36 - "DomainConverter.py"
Cohesion: 0.16
Nodes (8): convert_domain(), generate_converted_bundle(), read_domain(), reservation_value(), to_genius(), to_geniusweb(), to_negotiator(), write_xml()

### Community 37 - "LogTable"
Cohesion: 0.08
Nodes (3): EstimatorMetricLogger, sort_y_axis(), LogTable

### Community 38 - "AbstractAgent"
Cohesion: 0.09
Nodes (3): Accept, AbstractAgent, session_operation()

### Community 43 - "AgentKN"
Cohesion: 0.16
Nodes (3): AgentKN, bidSearch, strategy

### Community 51 - "BundleModel"
Cohesion: 0.10
Nodes (4): BundleModel, generate_domain_bundle(), load_domain_bundle(), DomainGenerationError

### Community 70 - "bundle_example.yaml"
Cohesion: 0.11
Nodes (17): balance_ranges, max_try, namespace, opposition_ranges, prefix, repeat, seed, settings (+9 more)

### Community 80 - "TournamentConfig.py"
Cohesion: 0.27
Nodes (4): domain_folder(), is_domain_folder(), domain_identifiers(), load_tournament_config()

### Community 83 - ".analyze_moves"
Cohesion: 0.13
Nodes (6): MoveAnalyzeLogger, calculate_awareness(), calculate_behavior_sensitivity(), calculate_move_correlation(), get_move(), get_move_distribution()

### Community 85 - "install.sh script"
Cohesion: 0.47
Nodes (9): as_root(), fail(), install_python(), missing_python_help(), py_version(), install.sh script, find_python(), step() (+1 more)

### Community 97 - "Action"
Cohesion: 0.09
Nodes (5): Action, Offer, SessionReplay, reservation_floor(), wrapper()

### Community 114 - "generate_profile"
Cohesion: 0.25
Nodes (5): generate_profile(), issue_weight(), get_n_digit_float(), get_name(), normalize()

### Community 115 - ".__init__"
Cohesion: 0.07
Nodes (5): Preference, ANLFrequencyOpponentModel, GeniusWebFrequencyOpponentModel, SmithFrequencyOpponentModel, IssueEstimator

## Knowledge Gaps
- **1 isolated node(s):** `negolog`
  These have ≤1 connection - possible missing edges. (Counts symbols only; 887 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **100 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Bid` connect `Bid` to `EstimatedPreference`, `NiceTitForTat`, `AbstractLogger`, `AgentGG`, `Caduceus2015`, `Session`, `SimilarityMap`, `typing`, `AgentBuyog`, `BidChooser`, `CUHKAgent`, `RandomDance`, `Rubick`, `NegotiatingInfo`, `OppSimilarityMap`, `IssueManager`, `Nozomi`, `ParsAgent`, `Issue`, `LuckyAgent2022`, `Tournament.py`, `BidSpace`, `.normal_distribution`, `AbstractAgent`, `BidDetails`, `.bids`, `AgentKN`, `HybridAgent`, `ChargingBoul`, `bidSearch`, `negotiatingInfo`, `Yushu`, `negotiatingInfo`, `AhBuNeAgent`, `AntHeartAgent`, `HardHeaded`, `IAMhaggler`, `.__init__`, `.vectorized_utilities`, `BayesianOpponentModel`, `OpponentInfo`, `DreamTeam109Agent`, `KBAgent`, `Agent007`, `ConflictBasedOpponentModel`, `YXAgent`, `HybridAgentWithOppModel`, `EstimatedMoveLogger`, `AgentK`, `SAGAAgent`, `.get_utility`, `ExploitAgent`, `.on_accept`, `.analyze_moves`, `GahboninhoOpponentModel`, `strategy`, `ParsCatAgent`, `.get_combined_metrics`, `BuyogOpponentModel`, `MICROAgent`, `IssueIterator`, `BoulwareAgent`, `Action`, `LinearAgent`, `reservation_floor`, `.update_issues`, `EstimatedUtilityLogger`, `ConcederAgent`, `.__eq__`, `.__hash__`, `.__repr__`, `.__str__`, `.__init__`, `BidPoint`?**
  _High betweenness centrality (0.301) - this node is a cross-community bridge._
- **Are the 17 inferred relationships involving `Bid` (e.g. with `Action` and `AbstractAgent`) actually correct?**
  _`Bid` has 17 INFERRED edges - model-reasoned connections that need verification._
- **What connects `negolog` to the rest of the system?**
  _1 weakly-connected nodes found - possible missing edges._
- **Should `EstimatedPreference` be split into smaller, more focused modules?**
  _Cohesion score 0.07661290322580645 - nodes in this community are weakly interconnected._
- **Why does `Preference` connect `.__init__` to `EstimatedPreference`, `Bid`, `AbstractLogger`, `AgentGG`, `Caduceus2015`, `SimilarityMap`, `domain_generator/__init__.py`, `typing`, `BidChooser`, `CUHKAgent`, `RandomDance`, `NegotiatingInfo`, `OppSimilarityMap`, `Issue`, `Tournament.py`, `BidSpace`, `.normal_distribution`, `AbstractAgent`, `BidDetails`, `.bids`, `AgentKN`, `bidSearch`, `negotiatingInfo`, `negotiatingInfo`, `.__init__`, `.vectorized_utilities`, `BayesianOpponentModel`, `OpponentInfo`, `ConflictBasedOpponentModel`, `GeneticAlgorithm`, `build_kb.py`, `.get_utility`, `GahboninhoOpponentModel`, `strategy`, `BuyogOpponentModel`, `SessionManager`, `.update_issues`, `.get_random_bid`?**
  _High betweenness centrality (0.087) - this node is a cross-community bridge._
- **Are the 15 inferred relationships involving `Preference` (e.g. with `AbstractAgent` and `EstimatedPreference`) actually correct?**
  _`Preference` has 15 INFERRED edges - model-reasoned connections that need verification._
- **Should `tournament_graphs.py` be split into smaller, more focused modules?**
  _Cohesion score 0.05367231638418079 - nodes in this community are weakly interconnected._