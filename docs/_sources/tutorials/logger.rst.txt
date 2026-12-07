Your First Logger
=================

Loggers are NegoLog's analysis modules. A logger is called back during the tournament, writes its own columns into
the session and tournament logs, and can produce summaries and graphs at the end. In this tutorial, you write a
logger that measures how much each agent concedes.

Callbacks
---------

A logger extends :class:`~nenv.logger.AbstractLogger.AbstractLogger` and overrides only the callbacks it needs:

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Callback
     - Called / returns
   * - ``initiate()``
     - Once, when the logger is created. Use it instead of the constructor.
   * - ``before_session_start(session)``
     - Before each session. Reset the session variables. Returns the list of namespaces of the logger.
   * - ``on_offer(agent, offer, time, session)``
     - On each offer. Returns a row merged into the **session log**.
   * - ``on_accept(agent, offer, time, session)``
     - When an agent accepts an offer (*Accept* action). Returns a row merged into the *Accept* row of the
       **session log**.
   * - ``on_agreement(agent, offer, time, session)``
     - When the session ends with an agreement. Returns a row merged into the final row.
   * - ``on_failure(time, session)``
     - When the session ends without an agreement (including errors and time-outs). Returns a row merged into the
       final row.
   * - ``on_session_end(final_row, session)``
     - After each session. Returns a row merged into the **tournament log**.
   * - ``on_tournament_end(tournament_logs, agent_names, domain_names, estimator_names)``
     - Once, after all sessions. Write summaries and graphs here.

The rows are nested dictionaries (``LogRow``): **namespace → column → value**, e.g.,
``{"Concession": {"OwnUtility": 0.8}}``. The namespaces keep the columns of different loggers apart; return ``{}`` if
there is nothing to log.

The ``session`` object gives access to the agents (``session.agentA``, ``session.agentB``) with their preferences and
opponent models, the bid space (``session.bidSpace``) and the round (``session.round``).

Step 1: Implement the logger
----------------------------

Save the following as ``my_logger.py``:

.. code-block:: python

   from typing import Dict, FrozenSet, List, Type

   import pandas as pd

   from nenv import Bid, Session
   from nenv.logger import AbstractLogger, BidSpaceLogger
   from nenv.utils import LogRow, LogTable


   class ConcessionLogger(AbstractLogger):
       """
           **Concession Logger**:
               It logs the utility of each offer for the offering agent, and the total concession of both agents in
               each session (i.e., the utility of the first offer minus the utility of the lowest offer). At the end
               of the tournament, it summarizes the average concession and Nash distance of each agent.
       """
       own_utilities: Dict[str, List[float]]   #: The utilities of the offers for the offering agent, for 'A' and 'B'

       @staticmethod
       def dependencies() -> FrozenSet[Type[AbstractLogger]]:
           return frozenset({BidSpaceLogger})  # NashDistance column is needed in on_tournament_end

       def before_session_start(self, session: Session) -> List[str]:
           self.own_utilities = {"A": [], "B": []}  # Reset for each session

           return ["Concession"]

       def on_offer(self, agent: str, offer: Bid, time: float, session: Session) -> LogRow:
           agent_object = session.agentA if agent == "A" else session.agentB

           utility = agent_object.preference.get_utility(offer)

           self.own_utilities[agent].append(utility)

           return {"Concession": {"OwnUtility": utility}}

       def on_session_end(self, final_row: LogRow, session: Session) -> LogRow:
           row = {}

           for agent in ["A", "B"]:
               utilities = self.own_utilities[agent]

               row[f"Agent{agent}Concession"] = utilities[0] - min(utilities) if len(utilities) > 0 else 0.

           return {"Concession": row}

       def on_tournament_end(self, tournament_logs: LogTable, agent_names: List[str], domain_names: List[str],
                             estimator_names: List[str]):
           results = tournament_logs.merge(["TournamentResults", "Concession"])

           # One row per agent per session
           agent_a = results[["TournamentResults.AgentA", "Concession.AgentAConcession",
                              "TournamentResults.NashDistance"]]
           agent_b = results[["TournamentResults.AgentB", "Concession.AgentBConcession",
                              "TournamentResults.NashDistance"]]

           agent_a.columns = agent_b.columns = ["AgentName", "Concession", "NashDistance"]

           summary = pd.concat([agent_a, agent_b]).groupby("AgentName").mean()

           summary.to_csv(self.get_path("concession_summary.csv"))

What happens:

- ``on_offer`` writes ``OwnUtility`` into the ``Concession`` namespace of each row of the **session log**.
- ``on_session_end`` writes ``AgentAConcession`` and ``AgentBConcession`` into the **tournament log**.
- ``on_tournament_end`` reads the tournament log as a data frame via
  :meth:`~nenv.utils.LogTable.LogTable.merge` (columns are named ``Namespace.Column``), and saves a summary into the
  result directory via ``self.get_path``.

Step 2: Declare the dependencies
--------------------------------

The summary uses the ``NashDistance`` column of ``BidSpaceLogger``. Therefore, ``dependencies()`` returns
``BidSpaceLogger``: the tournament calls the callbacks of ``BidSpaceLogger`` before ``ConcessionLogger``, so its
columns are available in ``final_row`` and ``tournament_logs``. If a dependency is missing in ``loggers``, the
tournament stops with an error before it starts.

Step 3: Run it
--------------

.. code-block:: yaml

   agents:
     - BoulwareAgent
     - ConcederAgent
     - HardHeaded
   domains: ["NoNoise_S_OppMed_BalZero_2", "S_OppMed_BalMed_1"]
   deadline_round: 100
   loggers:
     - my_logger.ConcessionLogger
     - BidSpaceLogger
   result_dir: results/my_logger
   seed: 42

``results/my_logger/concession_summary.csv`` (the same with ``seed: 42``):

.. code-block:: text

   AgentName,Concession,NashDistance
   Boulware,0.26774277375,0.18483110596803057
   Conceder,0.32994462625,0.18610421797598992
   HardHeaded,0.004913685000000001,0.2888275540958237

Parallel sessions and session data
----------------------------------

With ``n_worker`` greater than 1, the session callbacks run in **worker processes**, while ``on_tournament_end`` runs
in the main process. Therefore:

- Do **not** use the variables assigned to ``self`` in the session callbacks (e.g., ``self.own_utilities``) in
  ``on_tournament_end``. Pass the values via the returned rows, as above.
- The rows of ``tournament_logs`` are in the completion order of the sessions.

For data that does not fit into the log columns (e.g., a list per session), use ``save_session_data`` in a session
callback and ``load_session_data`` in ``on_tournament_end``. The data is pickled into ``logger_data/`` in the result
directory:

.. code-block:: python

   class ConcessionCurveLogger(ConcessionLogger):
       def on_session_end(self, final_row: LogRow, session: Session) -> LogRow:
           self.save_session_data(session, self.own_utilities)

           return super().on_session_end(final_row, session)

       def on_tournament_end(self, tournament_logs: LogTable, agent_names: List[str], domain_names: List[str],
                             estimator_names: List[str]):
           super().on_tournament_end(tournament_logs, agent_names, domain_names, estimator_names)

           for row in tournament_logs.to_data_frame("TournamentResults").to_dict("records"):
               own_utilities = self.load_session_data(row)  # {"A": [...], "B": [...]} of that session

               # e.g., draw the concession curves of the session

Similarly, ``self.load_session_log(row)`` loads the session log of a tournament log row as a ``LogTable``.

Tips
----

- Keep the per-offer work cheap: the time spent in the loggers does not count for the deadline, but it slows down
  the tournament.
- Use distinct namespaces. With ``log_format: Excel``, each namespace is a sheet, and the sheet names are limited to
  31 characters.
- To draw graphs in the configured ``drawing_format``, use ``nenv.utils.draw_line`` and ``nenv.utils.draw_heatmap``.
- A logger can be replayed on a finished tournament without running the agents: add it to ``loggers`` and use
  ``--replay`` (see :doc:`log_analysis`).
- The built-in loggers in ``nenv/logger/`` are good examples, e.g., ``BidSpaceLogger`` (simple) and
  ``TournamentSummaryLogger`` (tournament summary).

Next: :doc:`pairing_scheme`.
