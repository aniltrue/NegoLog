Results and Logs
================

All outputs of a tournament are written into ``result_dir``. Which files exist depends on the selected loggers.

Output files
------------

.. list-table::
   :header-rows: 1
   :widths: 38 22 40

   * - Path in ``result_dir``
     - Created by
     - Content
   * - ``results.<ext>``
     - Tournament
     - **Tournament log**: one row per session (``TournamentResults`` namespace) plus the logger columns.
   * - ``results_backup.<ext>``
     - Tournament
     - The tournament log before the tournament-level analysis (``on_tournament_end``).
   * - ``sessions/<AgentA>_<AgentB>_Domain<name>.<ext>``
     - Session
     - **Session log**: one row per offer (``Session`` namespace) plus the logger columns. The repetitions end with
       ``_repeat2``, ``_repeat3``, etc.
   * - ``domains.xlsx``
     - Tournament
     - Information of the domains in the tournament (size, opposition, Nash & Kalai points, etc.).
   * - ``summary.xlsx``
     - ``TournamentSummaryLogger``
     - Per-agent summary (average, median and standard deviation of the utilities, rounds, distances, acceptance
       rate, etc.). Sheets: ``Summary`` (all sessions), ``Summary Agreement`` (agreements) and
       ``Summary without Error``.
   * - ``opponent model/``
     - Estimator loggers
     - ``estimator_summary.xlsx`` (final metrics per opponent model), metric plots and CSV files (e.g.,
       ``estimator_rmse.png``), ``statistical_tests/`` (``EstimatorStatisticalTestLogger``),
       ``domain_correlations/`` (``EstimatorDomainCorrelationLogger``), and the outputs of the other estimator
       loggers.
   * - ``tournament_graphs/``
     - ``FinalGraphsLogger``
     - Heatmaps of the agents' performance against each other.
   * - ``statistical_tests/``
     - ``StatisticalTestLogger``
     - Heatmaps of the mean differences of each reference agent with the adjusted p-values (the significant ones in
       bold), and ``statistical_tests.xlsx`` with all comparisons and the raw and adjusted p-values.
   * - ``domain_correlations/``
     - ``DomainCorrelationLogger``
     - Heatmaps of the Spearman correlations between the metrics of each agent and the domain characteristics with
       the adjusted p-values, and ``domain_correlations.xlsx``.
   * - ``domains/``
     - ``DomainGraphsLogger``, ``UtilityDistributionLogger``
     - Domain-by-domain graphs.
   * - ``logger_data/``
     - Loggers
     - Data saved by ``save_session_data`` (see :doc:`../tutorials/logger`).

``<ext>`` is the extension of ``log_format``: ``.csv``, ``.parquet`` or ``.xlsx``.

Log formats
-----------

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - ``log_format``
     - Description
   * - ``CSV``
     - **Default.** A single table whose first two header rows are the namespaces and the columns, separated by
       commas (``,``). The types are inferred while loading.
   * - ``CSV-Semicolon``
     - Same as ``CSV``, but separated by semicolons (``;``), e.g., for the spreadsheet applications whose regional
       settings expect them. The decimal separator is still a point (``.``).
   * - ``Parquet``
     - A single table which keeps the column types. The fastest to write and read, and the smallest; recommended for
       large tournaments.
   * - ``Excel``
     - A sheet for each namespace, for manual inspection in a spreadsheet application. Slow for large tournaments.
       Note that Excel limits the sheet names to 31 characters.

``--continue`` and ``--replay`` read the logs in the configured ``log_format``, so keep it unchanged. The two
CSV formats have the same file extension, but they are not interchangeable.

Namespaces and ``LogTable``
---------------------------

A log is a :class:`~nenv.utils.LogTable.LogTable`: a single table where each row is a log row and each column is a
*(Namespace, Column)* pair. The namespaces keep the columns of different components apart; e.g., each opponent model
writes its ``RMSE`` into its own namespace.

.. code-block:: python

   from nenv.utils import LogTable

   log = LogTable.load("results/quickstart/results.csv", "CSV")

   results = log.to_data_frame("TournamentResults")      # Columns of a namespace
   table = log.to_data_frame()                            # All columns as (Namespace, Column) pairs
   merged = log.merge(["TournamentResults", "Bayesian Opponent Model"])  # "Namespace.Column" columns

   print("Bayesian Opponent Model" in log)               # Check whether a namespace exists

The namespace of an opponent model is its display name (``name`` property), e.g., ``Bayesian Opponent Model``.

Tournament log columns
----------------------

The ``TournamentResults`` namespace has the following columns:

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Column
     - Description
   * - ``AgentA``, ``AgentB``
     - Names of the agents. AgentA receives *profileA* and makes the first offer.
   * - ``Result``
     - ``Agreement``, ``Failure`` (deadline without agreement), ``Error`` (an agent raised an exception or made an
       invalid action) or ``TimedOut`` (an agent did not respond in time).
   * - ``Who``
     - The agent (``A`` or ``B``) who accepted, or who caused the error/time-out.
   * - ``Round``, ``Time``, ``NumOffer``
     - The round, normalized time and the number of offers when the session ended.
   * - ``AgentAUtility``, ``AgentBUtility``
     - Utilities of the outcome. Without an agreement, the reservation bid is the outcome, i.e., the reservation
       values (0 without a reservation bid). The agent which caused an error or a time-out gets 0.
   * - ``ProductScore``, ``SocialWelfare``
     - Product and sum of the utilities.
   * - ``BidContent``
     - The agreed bid. Without an agreement, the reservation bid (empty without a reservation bid).
   * - ``ElapsedTime``, ``SessionRealTime``
     - Negotiation time and the total real time of the session (including the loggers), in seconds.
   * - ``DomainName``, ``DomainSize``, ``IssueSize``
     - Domain information.
   * - ``DeadlineTime``, ``DeadlineRound``
     - The deadlines.
   * - ``FilePath``
     - Path of the session log.

``BidSpaceLogger`` adds ``NashDistance`` and ``KalaiDistance`` columns. The estimator loggers add the final metrics
(``RMSE``, ``Spearman``, ``KendallTau``, ``Pearson``) under the namespace of each opponent model.

Session log columns
-------------------

The ``Session`` namespace has one row per offer, and a final ``Accept`` row if the session ends with an agreement:

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Column
     - Description
   * - ``Round``, ``Time``
     - Round and normalized time of the action.
   * - ``Who``, ``Action``
     - The agent (``A`` or ``B``) and its action (``Offer`` or ``Accept``).
   * - ``AgentAUtility``, ``AgentBUtility``
     - Utilities of the offered bid for both agents.
   * - ``ProductScore``, ``SocialWelfare``
     - Product and sum of the utilities.
   * - ``BidContent``
     - The offered bid as a dictionary of issue-value pairs.
   * - ``ElapsedTime``
     - Elapsed negotiation time in seconds.

``EstimatorMetricLogger`` adds, for each opponent model, the metrics of both agents' estimations at each offer (e.g.,
``AgentAEstimatedRMSE``, ``AgentBEstimatedRMSE``) and their average (``RMSE``).

Opponent model metrics
----------------------

:meth:`~nenv.OpponentModel.AbstractOpponentModel.calculate_error` compares the estimated
preferences with the real preferences of the opponent over **all bids** of the domain:

.. list-table::
   :header-rows: 1
   :widths: 20 15 65

   * - Metric
     - Better
     - Description
   * - RMSE
     - Lower
     - Root mean squared error between the real and estimated utilities.
   * - Spearman
     - Higher
     - Rank correlation of the bids.
   * - Kendall-Tau
     - Higher
     - Rank correlation of the bids, based on the pairwise orderings.
   * - Pearson
     - Higher
     - Linear correlation between the real and estimated utilities.
   * - SMAPE
     - Lower
     - Symmetric mean absolute percentage error, in [0, 200]. Calculated by ``calculate_error``, not logged by the
       built-in loggers.

Tied utilities receive tied ranks. If a correlation cannot be calculated (e.g., the estimated utilities are constant,
as in the uniform initial estimation), it is 0.

Note that the model metrics measure the **estimation**, not the negotiation performance: adding a model to
``estimators`` does not change the decisions of the agents.
