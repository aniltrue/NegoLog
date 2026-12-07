Built-in Components
===================

NegoLog has three kinds of configurable components: **agents** negotiate, **opponent models** estimate the
opponent's preferences, and **loggers** analyze the negotiations. Use the class names below in the tournament
configuration. Your own components can be given by their full import path (e.g., ``my_agents.MyAgent``).

.. note::

   The agents and opponent models are re-implemented in Python from their original papers and (mostly Java)
   implementations. Each class documents its reference; see the :doc:`../api/index`.

Agents
------

Baselines
~~~~~~~~~

The time-based baselines concede according to a Bézier curve of the normalized time,
:math:`TU = (1 - t)^2 P_0 + 2 (1 - t) t P_1 + t^2 P_2` [#faratin]_ [#vahidov]_. They are short and useful
entry points to read the agent interface.

.. list-table::
   :header-rows: 1
   :widths: 28 72

   * - Class name
     - Description
   * - ``BoulwareAgent``
     - Concedes slowly at the beginning and quickly near the deadline.
   * - ``ConcederAgent``
     - Concedes quickly at the beginning.
   * - ``LinearAgent``
     - Concedes linearly in time.
   * - ``MICROAgent``
     - MiCRO: Concedes only when the opponent concedes (de Jonge, 2022). ANAC 2023 runner-up.

ANAC agents and others
~~~~~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 28 22 50

   * - Class name
     - Origin
     - Description
   * - ``AgentK``
     - ANAC 2010 winner
     - Compromises towards the estimated maximum utility of the opponent's offers; probabilistic acceptance.
   * - ``Yushu``
     - ANAC 2010 runner-up
     - Conservative concession depending on the estimated remaining rounds and the opponent's competitiveness.
   * - ``Nozomi``
     - ANAC 2010 third place
     - Changes its previous offer value by value: compromise, keep, approach the opponent's offer or restore.
   * - ``HardHeaded``
     - ANAC 2011 winner
     - Does not concede until the end; selects among similar bids via a frequency opponent model.
   * - ``Gahboninho``
     - ANAC 2011 runner-up
     - Puts pressure on the opponent depending on its estimated noise; offers the best received bid at the end.
   * - ``NiceTitForTat``
     - ANAC 2011
     - Tit-for-tat with respect to its own utility, aiming for the Nash point estimated by a Bayesian model.
   * - ``CUHKAgent``
     - ANAC 2012 winner
     - Adaptive concession based on the opponent's concession degree, with a frequency opponent model.
   * - ``AgentLG``
     - ANAC 2012 runner-up
     - Cycles through its best bids, slowly allowing lower bids depending on the opponent's value frequencies.
   * - ``IAMhaggler``
     - ANAC 2012 Nash category winner
     - Predicts the opponent's future concession via Gaussian process regression.
   * - ``Atlas3Agent``
     - ANAC 2015 winner
     - Concession based on the expected lower limit, with relative-utility search and opponent bid frequencies.
   * - ``AgentBuyog``
     - ANAC 2015 finalist
     - Estimates the opponent's concession function and concedes towards the estimated Kalai point.
   * - ``Kawaii``
     - ANAC 2015 finalist
     - Time-dependent threshold with bid search.
   * - ``ParsAgent``
     - ANAC 2015 runner-up
     - Hybrid of time-dependent, random and frequency-based bidding.
   * - ``RandomDance``
     - ANAC 2015 third place
     - Randomly weighted utility estimations of the opponent.
   * - ``Caduceus``
     - ANAC 2016 winner
     - Portfolio of negotiation experts which vote for the bids and the acceptance.
   * - ``Caduceus2015``
     - Sub-agent of Caduceus
     - Moves from high utility offers toward the estimated Nash product.
   * - ``ParsCatAgent``
     - ANAC 2016 runner-up
     - Samples bids around a changing utility threshold.
   * - ``YXAgent``
     - ANAC 2016 runner-up
     - Utility thresholds with issue/value frequencies of the opponent.
   * - ``PonPokoAgent``
     - ANAC 2017 winner
     - Randomly selects one of five bidding patterns at the start.
   * - ``AgentKN``
     - ANAC 2017 Nash category runner-up
     - Bid search combined with the opponent's value frequencies.
   * - ``Rubick``
     - ANAC 2017 third place
     - Time-based conceder with randomized concession and frequency-based bid selection. Learns the best offers of
       the opponents across sessions (``learning``).
   * - ``AgentGG``
     - ANAC 2019 winner
     - Importance maps of the values for both sides instead of utilities.
   * - ``SAGAAgent``
     - ANAC 2019 third place
     - Time-based bidding and probabilistic acceptance. (Its genetic algorithm for self-preference estimation is
       disabled since the preferences are known.)
   * - ``AhBuNeAgent``
     - ANAC 2020 winner
     - Heuristic bidding based on the most-desired known outcome, with value constraints.
   * - ``LuckyAgent2022``
     - ANAC 2022 participant
     - Time-dependent bidding with a stop-learning multi-armed bandit, and a frequency opponent model. Learns
       across sessions (``learning``).
   * - ``DreamTeam109Agent``
     - ANAC 2022 winner
     - Hardliner which offers among its top bids; learns when to concede to each opponent from the failures across
       sessions (``learning``).
   * - ``ChargingBoul``
     - ANAC 2022 runner-up
     - Boulware with an increasingly wide random bid window; re-proposes the best received bid. Learns the
       opponent's strategy (Boulwarish, Hardliner or Conceder) across sessions (``learning``).
   * - ``Agent007``
     - ANAC 2022 social welfare runner-up
     - Best of random bids, then composes its bid from the values good for both sides (offer frequencies).
   * - ``ExploitAgent``
     - ANAC 2023 winner
     - Targets the own and the estimated opponent utilities on a quarter circle (ANL Frequency opponent model).
       Adapts its concession across sessions (``learning``).
   * - ``AntHeartAgent``
     - ANAC 2023 social welfare winner
     - MiCRO with larger concession steps near the deadline (MaCRO); enlarges the steps across sessions
       (``learning``).
   * - ``HybridAgent``
     - Keskin et al., 2021
     - Combines time-based and behavior-based (tit-for-tat) concession.
   * - ``HybridAgentWithOppModel``
     - Yesevi et al., 2022; Doğru et al., 2025
     - Hybrid agent which selects bids via an opponent model.
   * - ``CBOMAgent``
     - Keskin et al., 2023
     - Hybrid target utility; selects unused bids maximizing the product with the CBOM estimation.
   * - ``KBAgent``
     - Oshrat et al., 2009
     - Human-agent negotiation via a knowledge base (KB) of past sessions; adapted to NegoLog with a KB built from
       an agent tournament on the Human domains (20 rounds).

The display name of an agent (its ``name`` property, used in the logs) may differ from its class name, e.g.,
``ConcederAgent`` → ``Conceder``.

The agents which learn across sessions (``Rubick``, ``LuckyAgent2022``, ``DreamTeam109Agent``, ``ChargingBoul``,
``ExploitAgent`` and ``AntHeartAgent``) use the opponent name and their storage only if ``learning`` is enabled (see
:ref:`learning-across-sessions`). Otherwise, they use the default strategy of their first negotiation with an
opponent.

Opponent models
---------------

Use these class names in ``estimators``. All opponent models start from a uniform estimation, where all bids have the
same utility.

.. list-table::
   :header-rows: 1
   :widths: 34 66

   * - Class name
     - Description
   * - ``ClassicFrequencyOpponentModel``
     - The frequency model of HardHeaded (van Krimpen et al., 2013): Value weights grow with their frequencies; issue
       weights grow when the value of the issue does not change between consecutive offers.
   * - ``WindowedFrequencyOpponentModel``
     - Compares the value frequencies of consecutive windows of 25 offers to detect the concession on each issue
       (Tunalı et al., 2017; Sanchez-Anguix et al., 2021).
   * - ``BayesianOpponentModel``
     - Bayesian learning over the hypotheses of issue weights and value evaluations, assuming a time-dependent
       concession of the opponent (Hindriks & Tykhonov, 2008).
   * - ``ConflictBasedOpponentModel``
     - Compares each offer with the previous offers to update the value and issue orderings (Keskin et al., 2023).
   * - ``CUHKOpponentModel``
     - The value-frequency model of CUHKAgent with equal issue weights (Hao & Leung, 2014).
   * - ``SmithFrequencyOpponentModel``
     - The frequency model of Agent Smith (van Galen Last, 2012): Value weights are the value frequencies; issue
       weights are the frequencies of the most offered values.
   * - ``ANLFrequencyOpponentModel``
     - The frequency model of the ANL 2022 template agent, used by the top ANL 2022-2023 agents: Issue weights
       depend on how unevenly the values are offered.
   * - ``GahboninhoOpponentModel``
     - The model of Gahboninho (Ben Adar et al., 2013): Value counts with a bonus for the first offered value; issue
       weights are inverse to the variance of the value importance ranks.
   * - ``GeniusWebFrequencyOpponentModel``
     - The default frequency model of GeniusWeb (used by LuckyAgent2022): Equal issue weights; evaluation values are
       the value frequencies.
   * - ``BuyogOpponentModel``
     - The model of AgentBuyog: HardHeaded-like frequency learning with a learning rate decreasing over time; both
       the issue weights and the evaluation values are learned mostly early in the negotiation.
   * - ``StepwiseCOMBOpponentModel``
     - COMB-S (Chang & Fujita, 2024): Updates the hypotheses from the utility differences of consecutive offers.
   * - ``ExpectationCOMBOpponentModel``
     - COMB-E: Compares each offer with the expected (historical mean) utility.
   * - ``RegressionCOMBOpponentModel``
     - COMB-R: Fits a linear regression of the offered utilities over the most recent 500 offers.

Loggers
-------

Outcome and behavior analysis
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 30 20 50

   * - Class name
     - Requires
     - Output
   * - ``BidSpaceLogger``
     -
     - Distances of the offers and the outcome to the Nash and Kalai points.
   * - ``TournamentSummaryLogger``
     - ``BidSpaceLogger``
     - ``summary.xlsx``: Per-agent statistics.
   * - ``FinalGraphsLogger``
     - ``BidSpaceLogger``
     - ``tournament_graphs/``: Heatmaps of the agents' performance against each other.
   * - ``StatisticalTestLogger``
     - ``BidSpaceLogger``
     - ``statistical_tests/``: Significance tests of each reference agent against the others (crossed bootstrap
       with the Holm correction) as heatmaps and ``statistical_tests.xlsx``.
   * - ``DomainCorrelationLogger``
     - ``BidSpaceLogger``
     - ``domain_correlations/``: Spearman correlations of each agent's metrics with the domain size, number of
       issues, opposition and absolute balance score (permutation test with the Holm correction) as heatmaps and
       ``domain_correlations.xlsx``.
   * - ``DomainGraphsLogger``
     - ``BidSpaceLogger``
     - ``domains/``: The same graphs for each domain.
   * - ``UtilityDistributionLogger``
     -
     - Distributions of the offered utilities.
   * - ``MoveAnalyzeLogger``
     -
     - Move analysis of each agent (e.g., concession, selfish, nice moves): behavior sensitivity, awareness and move
       correlation.

Opponent model assessment
~~~~~~~~~~~~~~~~~~~~~~~~~

These loggers require at least one opponent model in ``estimators``.

.. list-table::
   :header-rows: 1
   :widths: 30 20 50

   * - Class name
     - Requires
     - Output
   * - ``EstimatorMetricLogger``
     -
     - RMSE, Spearman, Kendall-Tau and Pearson at **each offer**, with the plots over time and
       ``opponent model/estimator_summary.xlsx``. Expensive on large domains.
   * - ``EstimatorOnlyFinalMetricLogger``
     -
     - The same metrics only at the **end** of each session. Cheaper, but without the plots over time. Use one of
       these two loggers in a tournament.
   * - ``EstimatorStatisticalTestLogger``
     - ``EstimatorOnlyFinalMetricLogger`` or ``EstimatorMetricLogger``
     - ``opponent model/statistical_tests/``: Significance tests of each reference opponent model against the others
       on the final metrics (crossed bootstrap with the Holm correction) as heatmaps and ``statistical_tests.xlsx``.
   * - ``EstimatorDomainCorrelationLogger``
     - ``EstimatorOnlyFinalMetricLogger`` or ``EstimatorMetricLogger``
     - ``opponent model/domain_correlations/``: Spearman correlations of each opponent model's final metrics with the
       domain characteristics (permutation test with the Holm correction) as heatmaps and
       ``domain_correlations.xlsx``.
   * - ``EstimatedUtilityLogger``
     -
     - Estimated opponent utility, product score and social welfare at each offer.
   * - ``EstimatedBidSpaceLogger``
     -
     - Distances to the Nash and Kalai points in the estimated bid space.
   * - ``EstimatedParetoLogger``
     -
     - Precision, recall and F1 of the estimated Pareto frontier. Expensive.
   * - ``EstimatedMoveLogger``
     - ``MoveAnalyzeLogger``
     - Move classification performance of the opponent models, with confusion matrices.

A required logger must also be listed in ``loggers``; otherwise, the tournament stops with an error before it
starts. The tournament calls the required loggers first, regardless of the order in the configuration.

.. [#faratin] Peyman Faratin, Carles Sierra, and Nick R. Jennings. 1998. Negotiation decision functions for
   autonomous agents. Robotics and Autonomous Systems, 24(3-4), 159-182.
.. [#vahidov] Rustam M. Vahidov, Gregory E. Kersten, and Bo Yu. 2017. Human-Agent Negotiations: The Impact Agents'
   Concession Schedule and Task Complexity on Agreements. HICSS 2017.
