Quickstart
==========

This page runs a small tournament, then shows where the results are and how to read them. It takes a few minutes
after :doc:`installation`.

Run your first tournament
-------------------------

.. code-block:: console

   python run.py tournament_configurations/quickstart.yaml

The configuration (``tournament_configurations/quickstart.yaml``) is a small, complete example:

.. literalinclude:: ../../tournament_configurations/quickstart.yaml
   :language: yaml

Two agents, **Boulware** and **Conceder**, negotiate on domain ``NoNoise_S_OppMed_BalZero_2`` (3 issues with 6, 6
and 7 values, i.e., 252 possible bids). The ``RoundRobin`` pairing scheme runs **two sessions** by swapping the sides
of the agents. Each session ends with an agreement or at the 20th round. Meanwhile, two opponent models (Bayesian and
CUHK) observe the received offers of each agent, and the loggers evaluate the outcomes and the estimations.

When the tournament ends, the terminal prints ``Analysis has been completed.`` and the result folder may open in your
file manager.

.. important::

   A tournament deletes its ``result_dir`` before it starts (``clean_result_dir: true`` by default). Change
   ``result_dir`` to keep the results of a previous run.

What is in the results?
-----------------------

.. code-block:: text

   results/quickstart/
   ├── results.csv              ← Tournament log: one row per session
   ├── results_backup.csv       ← Tournament log before the tournament-level analysis
   ├── summary.xlsx             ← Per-agent summary (TournamentSummaryLogger)
   ├── domains.xlsx             ← Information of the domains in this tournament
   ├── sessions/
   │   ├── Boulware_Conceder_DomainNoNoise_S_OppMed_BalZero_2.csv   ← Session log: one row per offer
   │   └── Conceder_Boulware_DomainNoNoise_S_OppMed_BalZero_2.csv
   └── opponent model/          ← Opponent model evaluation (EstimatorMetricLogger)
       ├── estimator_summary.xlsx
       ├── estimator_rmse.png, estimator_rmse.csv, ...
       └── ...

The tournament and session logs are written in ``log_format``: ``CSV`` (default), ``CSV-Semicolon`` (separated by
``;``), ``Parquet`` (fastest and smallest) or ``Excel`` (a sheet for each namespace). Use ``log_format: Parquet`` for
large tournaments, or ``Excel`` to open the logs in a spreadsheet application.

Read the results in Python
--------------------------

The logs are :class:`~nenv.utils.LogTable.LogTable` objects. Each column of a log belongs to a *namespace*, e.g.,
``Session`` for the offers, or the name of an opponent model for its metrics. Save the following as
``inspect_results.py`` and run ``python inspect_results.py``:

.. code-block:: python

   from nenv.utils import LogTable

   # Tournament log: the outcome of each session
   results = LogTable.load("results/quickstart/results.csv", "CSV")
   outcomes = results.to_data_frame("TournamentResults")
   print(outcomes[["AgentA", "AgentB", "Result", "Round", "AgentAUtility", "AgentBUtility"]])

   # Session log: the offers of a session
   session = LogTable.load("results/quickstart/sessions/Boulware_Conceder_DomainNoNoise_S_OppMed_BalZero_2.csv", "CSV")
   offers = session.to_data_frame("Session")
   print(offers[["Round", "Who", "Action", "AgentAUtility", "AgentBUtility"]].tail())

   # Opponent model metrics of each offer, merged with the offers row by row
   rows = session.merge(["Session", "Bayesian Opponent Model"])
   print(rows[["Session.Round", "Session.Who", "Bayesian Opponent Model.RMSE"]].tail())

The most important columns of the tournament log are:

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Column
     - Meaning
   * - ``AgentA``, ``AgentB``
     - AgentA receives *profileA* and makes the first offer; AgentB receives *profileB*.
   * - ``Result``
     - ``Agreement`` (agreement), ``Failure`` (deadline without agreement), ``Error`` (an agent raised an
       exception) or ``TimedOut`` (an agent exceeded the time limit). ``Who`` tells which agent.
   * - ``Round``, ``Time``
     - The round (starting from 0) and the normalized time (in [0, 1]) when the session ended.
   * - ``AgentAUtility``, ``AgentBUtility``
     - The utility of the outcome for each agent. Without an agreement, the reservation bid is the outcome, i.e., the
       reservation values (0 without a reservation bid).
   * - ``ProductScore``, ``SocialWelfare``
     - Product and sum of the utilities.
   * - ``NashDistance``, ``KalaiDistance``
     - Distance of the outcome to the Nash and Kalai points (``BidSpaceLogger``).
   * - ``FilePath``
     - Path of the session log.

See :doc:`../user_guide/results` for all output files and their columns.

Next steps
----------

- Learn the basic terms in :doc:`concepts`.
- Write your own configuration in :doc:`../user_guide/configuration`.
- Develop your first agent in :doc:`../tutorials/first_agent`.
- Prefer a graphical interface? See :doc:`../user_guide/web_ui`.
