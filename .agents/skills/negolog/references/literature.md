# Literature map: key findings for NegoLog work

How to use: pick the topic, cite the paper **and** the NegoLog component that implements it. Markers:
**[repo]** = cited in a NegoLog docstring (full reference via `catalog.py --full <Class>`), **[web]** = checked online
when this guide was written, **[verify]** = from memory; check the venue/year before citing it to the user. Never
present a [verify] entry as certain, and never add a finding that is not in the paper.

## 1. Foundations and game theory

- **Nash (1950)**, The bargaining problem, *Econometrica* 18(2). The Nash solution maximizes the product of the gains
  over the disagreement point (unique under symmetry, Pareto optimality, scale invariance, IIA).
  NegoLog: `BidSpace.nash_point`, `NashDistance`, `ProductScore`. [verify]
- **Kalai & Smorodinsky (1975)**, Other solutions to Nash's bargaining problem, *Econometrica* 43(3). Equal
  proportional gains (replaces IIA by monotonicity). NegoLog: `BidSpace.kalai_point`, `KalaiDistance`. [verify]
- **Rubinstein (1982)**, Perfect equilibrium in a bargaining model, *Econometrica* 50(1). Alternating offers with
  discounting have a unique subgame-perfect equilibrium with immediate agreement; patience is bargaining power. [verify]
- **Sandholm & Vulkan (1999)**, Bargaining with deadlines, AAAI. With a hard deadline and no discounting, equilibrium
  play waits until the deadline - the game-theoretic root of Boulware behavior and "deadline effects". [verify]
- **Rosenschein & Zlotkin (1994)**, *Rules of Encounter*, MIT Press. Monotonic concession protocol and the Zeuthen
  strategy (the side with less to lose from conflict concedes). [verify]
- **Raiffa (1982)**, *The Art and Science of Negotiation*. Integrative (multi-issue, logrolling) vs. distributive
  bargaining - why trading off unimportant issues reaches Pareto-better deals. [verify]
- **Faratin, Sierra & Jennings (1998)**, Negotiation decision functions for autonomous agents, *RAS* 24(3).
  Time-, resource- and behavior-dependent tactics (Boulware/Conceder, tit-for-tat). [repo] (Boulware, Conceder)
- **Hindriks, Jonker & Tykhonov (2011)**, Let's DANS! An analytic framework of negotiation dynamics and strategies,
  *Web Intelligence and Agent Systems* 9(4):319-335, doi:10.3233/WIA-2011-0221. Classifies each bidding step by
  the utility change of both sides (concession, selfish, fortunate, unfortunate, nice, silent) to analyze how
  sensitive a strategy is to the opponent's behavior. NegoLog: `nenv.utils.get_move`, `MoveAnalyzeLogger`,
  `EstimatedMoveLogger`. [web]
- Books: **Fatima, Kraus & Wooldridge (2014)** *Principles of Automated Negotiation*; **Jennings et al. (2001)**
  Automated negotiation: prospects, methods and challenges, *GDN* 10(2). [verify]

## 2. Protocols, platforms, architecture

- **Aydoğan et al. (2017)**, Alternating offers protocols for multilateral negotiation (SAOP). [repo] (`Session`)
- **Baarslag et al. (2014)**, Decoupling negotiating agents to explore the space of negotiation strategies (BOA:
  Bidding, Opponent model, Acceptance). BOA re-implementations of ANAC agents behave like the originals, so components
  can be recombined and compared in isolation. [repo] (`AbstractAgent`)
- **Lin et al. (2014)**, Genius: an integrated environment for supporting the design of generic automated
  negotiators, *Computational Intelligence* 30(1). [web]
- **Doğru et al. (2024)**, NegoLog, IJCAI 2024 Demo Track, doi:10.24963/ijcai.2024/998. [repo]

## 3. Bidding strategies

- **Tit-for-tat**: Baarslag, Hindriks & Jonker (2013) NiceTitForTat - reciprocate in the opponent's utility,
  aim for the estimated Nash point. [repo] (`NiceTitForTat`)
- **MiCRO**: de Jonge (2022), IJCAI, doi:10.24963/ijcai.2022/32 - a strategy with no opponent model or learning
  (concede one bid only when the opponent makes a new offer) beats top agents of ANAC 2012, 2013, 2018, 2019 on the
  linear bilateral domains; the paper argues these domains are too simple as a benchmark. Always include MiCRO as a
  baseline and test on harder domains (high opposition, large). [repo][web] (`MICROAgent`, `AntHeartAgent`)
- **Hybrid** time + behavior: Keskin et al. (2021). [repo] (`HybridAgent`)
- **Estimated opponent concession** (adaptive): AgentK (Kawaguchi 2012), Yushu (An & Lesser 2012), CUHKAgent
  (Hao & Leung 2014), Atlas3 (Mori & Ito 2017, ESS-based lower limit), Gahboninho (Ben Adar 2013). [repo]
- **Meta-agent (portfolio of experts)**: Güneş, Arditi & Aydoğan (2017), Collective voice of experts in multilateral
  negotiation, PRIMA 2017, LNCS 10621, doi:10.1007/978-3-319-69131-2_27 - experts vote by expertise to decide what
  to bid and accept (incremental portfolio) or vote per issue value (crossover); Caduceus won ANAC 2016 (individual utility). [repo]
  (`Caduceus`, `Caduceus2015`)
- **Gaussian process concession**: Williams et al. (2011), Using Gaussian processes to optimise concession in complex
  negotiations against unknown opponents, IJCAI; IAMhaggler2011 placed 3rd in ANAC 2011. [repo][web] (`IAMhaggler`)

## 4. Acceptance strategies

- **Baarslag, Hindriks & Jonker (2014)**, Effective acceptance conditions in real-time automated negotiation,
  *Decision Support Systems*. Decoupled acceptance conditions compared over many bidding strategies; combinations
  (AC_combi: AC_next, and near the deadline accept if the offer is at least the best offer of a recent time window)
  outperform the classic single conditions. [web] (title/claims) - exact definitions [verify]
- Razeghi, Yavuz & Aydoğan (2020), deep RL acceptance strategy - see section 8. [web]

## 5. Opponent modeling (preferences)

- **Survey**: Baarslag, Hendrikx, Hindriks & Jonker (2016), Learning about the opponent in automated bilateral
  negotiation: a comprehensive survey of opponent modeling techniques, *JAAMAS* 30(5). Taxonomy: learn the
  opponent's acceptance strategy, deadline, preferences, or bidding strategy. Start every OM design here. [web]
- **Baarslag et al. (2013)**, Predicting the performance of opponent models in automated negotiation, WI-IAT.
  Accuracy metrics (Pearson of bid utilities, ranking distance...) and how well they predict the benefit in the
  outcome. Simple frequency models were among the best. [repo] (metrics in `calculate_error`); details [verify]
- Frequency: HardHeaded (van Krimpen 2013), Agent Smith (van Galen Last 2012); windowed: Tunalı et al. (2017),
  parameters in Sanchez-Anguix et al. (2021). [repo]
- Bayesian: Hindriks & Tykhonov (2008), AAMAS. [repo]; scalable Bayesian COMB: Chang & Fujita (2024). [repo]
- Conflict-based (orderings): Keskin, Buzcu & Aydoğan (2023), *Applied Intelligence*. [repo]
- **Opposite Model** baseline (opponent utility = 1 - own utility, "a good initial guess"): Baarslag et al. (2013).
  [web] (`EstimatedPreference(..., "Opposite")`). A baseline, not a recommended start - reservations in
  `negolog-opponent-model/references/models.md`.
- Argument-based (text): **Nazari, Lucas & Gratch (2015)**, Opponent modeling for virtual human negotiators, IVA,
  doi:10.1007/978-3-319-21996-7_4 (offer heuristic + sentiment of preference statements; issue weights only);
  **Doğru, Keskin & Aydoğan (2025)**, *ACM TiiS* 15(1) (windowed frequentist + argument types; the model's
  parameters were tuned with a genetic algorithm on a collected human negotiation dataset). [web]
- LLM-based: **Kuru, Doğru, Doğan & Aydoğan (2025)**, Evaluating Theory-of-Mind in LLMs through opponent modeling,
  IVA '25, doi:10.1145/3717511.3747081 - LLMs infer issue/value weights from offer histories; better than
  Frequentist/Scientist (windowed) in balanced or small domains with moderate opposition, frequency models
  competitive in high-opposition domains; frequency models had higher RMSE. **Konishi et al. (2026)**, arXiv
  2604.15687: LLM-parsed utterances as likelihood in a Bayesian model (multi-party). [web]
- Prior knowledge: **Johnson & Gratch (2021)**, Comparing the accuracy of frequentist and Bayesian models in
  human-agent negotiation, IVA '21, 139-144, doi:10.1145/3472306.3478354 - 501 agent-vs-human salary negotiations
  (IAGO), Kendall tau of the issue ranking: frequentist (Nazari 2015) better than Bayesian with a uniform prior;
  Bayesian with an empirical prior (past negotiators) best, with a fixed-pie prior also better. [paper]
  Related: Lin, Kraus, Wilkenfeld & Barry (2008), *Artificial Intelligence* 172(6-7) (priors help Bayesian
  models; cited there) [verify]; fixed-pie bias: Bazerman & Neale (1983) [verify].
- Dialogue-based: **Chawla, Lucas, May & Gratch (2022)**, Opponent modeling in negotiation dialogues by related data
  adaptation, Findings of NAACL (arXiv 2205.00344) - BERT/RoBERTa ranker of the opponent's issue priorities from a
  partial dialogue (CaSiNo + DealOrNoDeal). [web]

## 6. Data-driven and time-series opponent behavior

- **Yesevi, Keskin, Doğru & Aydoğan (2023)**, Time series predictive models for opponent behavior modeling in
  bilateral negotiations (PRIMA 2022): LSTM and Transformer predict the utility of the opponent's next offer, trained
  offline on GeniusWeb sessions; not integrated into a strategy. `HybridAgentWithOppModel` was its baseline
  (data-collecting) agent; since the opponent's preferences are unknown at run time, the opponent-utility features
  came from one selected estimator (estimator loggers). The predictive models are not in NegoLog. [repo][web]
- Williams et al. (2011, 2012) GP regression over time windows. [repo] (`IAMhaggler`)
- AgentBuyog: weighted regression of the opponent's concession, leniency -> Kalai target. [repo] (`AgentBuyog`)
- **Chen & Weiss (2012)**, OMAC: wavelet decomposition + cubic spline prediction of opponent concession (ANAC 2012
  OMACagent). [verify]
- **Carbonneau, Kersten & Vahidov (2008)**, Predicting opponent's moves in electronic negotiations using neural
  networks, *Expert Systems with Applications*. [verify]
- **Oshrat, Lin & Kraus (2009)**, general opponent modeling from a knowledge base of past negotiations (KDE),
  AAMAS. [repo] (`KBAgent`)
- Practical lesson: build the dataset with a logger (`negolog-logger`), split train/test **by domain and opponent**,
  not by session, or results leak.

## 7. Competitions (ANAC / ANL) - what the winners did

- Overviews: ANAC 2010 (Baarslag et al. 2012), 2011 (Baarslag et al. 2013, *Artificial Intelligence* 198 [web]),
  2012 (Williams et al. 2014), 2010-2015 (Baarslag et al. 2015, *AI Magazine*), 2015 (Fujita et al. 2017), 2017
  repeated (Aydoğan et al. 2021), 2019 (Aydoğan et al. 2020), 2022 (Aydoğan et al. 2023), ANAC 2023 results; ANAC
  2025 challenges and results (arXiv 2604.13914). [repo][web]
- Winners in NegoLog: AgentK (2010), HardHeaded (2011), CUHKAgent (2012), Atlas3 (2015), Caduceus (2016),
  PonPokoAgent (2017), AgentGG (2019), AhBuNeAgent (2020), DreamTeam109Agent (ANL 2022), ExploitAgent (ANL 2023).
  Check the class docstring before stating a rank for any other agent.
- Recurring patterns (state as observations, cite the overview): late concession (Boulware-like), a cheap frequency
  model used to pick the opponent-best bid among iso-utility bids, end-game acceptance of the best received offer,
  and robustness across opponents beats being optimal against one.
- **Renting (2025)**, *Learning in Automated Negotiation* (PhD thesis, Leiden): rankings change with the evaluation
  criterion - report several metrics. [web]

## 8. Learning: reinforcement learning and repeated negotiation

- **Bakker et al. (2019)**, RLBOA: a modular RL framework for autonomous negotiating agents, AAMAS - tabular
  Q-learning on a compressed state/action space inside BOA. [web] (template: `negolog-agent/examples/rlboa`)
- **Razeghi, Yavuz & Aydoğan (2020)**, Deep reinforcement learning for acceptance strategy in bilateral
  negotiations, *Turkish J. EE & CS* 28(4), doi:10.3906/elk-1907-215. [web]
- **Arslan & Aydoğan (2022)**, Actor-critic reinforcement learning for bidding in bilateral negotiation, *Turkish
  J. EE & CS* 30(5):1695-1714, doi:10.55730/1300-0632.3899. Soft Actor-Critic (SAC): the action is the target utility of
  the next offer, from the previous offer exchanges and the remaining time; trained by self-play, with behavior
  cloning to speed up learning and an end-of-negotiation reward that includes the opponent's utility; needs no
  prior knowledge of the opponent or domain. Not implemented in NegoLog. [web] (abstract)
- **Bagga et al. (2020)**, A deep RL approach to concurrent bilateral negotiation (ANEGMA), IJCAI (arXiv 2001.11785);
  **Bagga & Paoletti et al. (2022)**, deep RL over interpretable strategy templates (arXiv 2201.02455). [web]
- **Sengupta, Mohammad & Nakadai (2021)**, RL-based strategies with adaptive strategy switching and an opponent
  classifier, AAMAS (arXiv 2102.03588). [web]
- **Renting et al. (2024)**, Towards general negotiation strategies with end-to-end RL, RLC (arXiv 2406.15096): GNN
  policy over the domain graph, generalizes to unseen domains. [web]
- **Higa et al. (2023)**, end-to-end RL for negotiation games (AAAI). [verify]
- Repeated negotiation / ANL: LuckyAgent2022 (Ebrahimnezhad 2022, stop-learning bandit), ChargingBoul (Shymanski
  2025), ExploitAgent (Renting 2023), DreamTeam109. [repo]

## 9. LLM-based negotiation

- Dialogue datasets in NegoLog `domains/Human`: Deal or No Deal (**Lewis et al. 2017**, EMNLP), CraigslistBargain
  (**He et al. 2018**, EMNLP, decoupling strategy and generation), CaSiNo (**Chawla et al. 2021**, NAACL). [verify]
- **Bianchi et al. (2024)**, How well can LLMs negotiate? NegotiationArena, ICML (arXiv 2402.05863): LLMs are
  exploitable by simple behavioral tactics. [web]
- LLM + utility tools: LLM agents for bargaining with utility-based feedback (arXiv 2505.22998); ASTRA (arXiv
  2503.07129: LP-optimized counteroffers chosen by LLM tactics). [web]
- Design lesson for NegoLog: keep utilities, bid search and acceptance thresholds in code; use the LLM as a
  strategist/selector over BOA components or for natural-language I/O (ANAC Human-Agent League), and always cache /
  rate-limit LLM calls - each `act` has a time-out.

## 10. Human-agent negotiation

- Lin & Kraus (2010), Can automated agents proficiently negotiate with humans?, *CACM*. [verify]
- Mell & Gratch (2017), IAGO, AAMAS. [verify]
- Vahidov, Kersten & Yu (2017), concession schedules vs. humans. [repo] (Boulware/Conceder/Linear)
- Keskin et al. (2021, 2023): Solver/Hybrid and CBOM for human-agent settings. [repo]
- **Doğru, Keskin & Aydoğan (2025)**, Taking into account opponent's arguments in human-agent negotiations, *ACM
  TiiS* 15(1), doi:10.1145/3691643. `HybridAgentWithOppModel` is a baseline agent there. [repo][web]

## 11. Evaluation methodology

- Opponent model metrics: RMSE, Pearson, Spearman, Kendall-tau (Baarslag 2013; Keskin 2023). [repo]
- Statistics: crossed (pigeonhole) bootstrap (Owen 2007; Owen & Eckles 2012), Holm (1979) correction, permutation
  p-values (Phipson & Smyth 2010). [repo] (`StatisticalTestLogger` & co.)
- Behavior: DANS move types, behavior sensitivity and awareness (Hindriks, Jonker & Tykhonov 2011, see section 1)
  [web] -> `MoveAnalyzeLogger`, `EstimatedMoveLogger`.
