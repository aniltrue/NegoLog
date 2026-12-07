Analyzing the Logs
==================

NegoLog logs every offer of every session. Besides the built-in summaries, you can load the logs with
`pandas <https://pandas.pydata.org/>`_ for your own analysis, e.g., statistical tests, custom plots, or a dataset to
train a learning agent. This tutorial uses the results of :doc:`../getting_started/quickstart`.

Loading the logs
----------------

The logs are :class:`~nenv.utils.LogTable.LogTable` objects. Load them with the file path and the ``log_format`` of
the tournament (the format is never inferred from the file extension):

.. code-block:: python

   from nenv.utils import LogTable

   tournament_log = LogTable.load("results/quickstart/results.csv", "CSV")

   results = tournament_log.to_data_frame("TournamentResults")    # A namespace as a data frame
   merged = tournament_log.merge()                                 # All namespaces, "Namespace.Column" columns

Outcome statistics
------------------

Each agent appears either as AgentA or AgentB in a session. To get per-agent statistics, stack both sides:

.. code-block:: python

   import pandas as pd

   as_a = results[["AgentA", "AgentAUtility"]].set_axis(["Agent", "Utility"], axis=1)
   as_b = results[["AgentB", "AgentBUtility"]].set_axis(["Agent", "Utility"], axis=1)

   print(pd.concat([as_a, as_b]).groupby("Agent")["Utility"].agg(["mean", "std", "count"]))

Keep the ``Result`` column in mind: ``Failure``, ``Error`` and ``TimedOut`` sessions are also outcomes. For example,
``results[results["Result"] == "Agreement"]`` keeps only the agreements.

.. tip::

   To test whether the differences between the agents are significant, use ``StatisticalTestLogger`` (and
   ``EstimatorStatisticalTestLogger`` for the opponent models) instead of a classical test on these rows. The
   sessions sharing a domain or an opponent are not independent, so a paired t-test or a Wilcoxon test reports too
   many significant differences; the loggers use the crossed bootstrap with the Holm correction.
   ``DomainCorrelationLogger`` tests whether the performance depends on the domain characteristics. See
   :doc:`../user_guide/components`.

A dataset of offers
-------------------

The ``FilePath`` column of the tournament log refers to the session log of each session. The script below combines the
offers of all sessions, with the metrics of an opponent model, into a single data frame:

.. code-block:: python

   import os

   import pandas as pd

   from nenv.utils import LogTable

   result_dir = "results/quickstart"
   log_format = "CSV"

   tournament_log = LogTable.load(os.path.join(result_dir, "results.csv"), log_format)
   results = tournament_log.to_data_frame("TournamentResults")

   datasets = []

   for row in results.to_dict("records"):
       file_name = os.path.basename(row["FilePath"])
       session_log = LogTable.load(os.path.join(result_dir, "sessions", file_name), log_format)

       offers = session_log.merge(["Session", "Bayesian Opponent Model"])
       offers = offers[offers["Session.Action"] == "Offer"]

       offers.insert(0, "DomainName", row["DomainName"])
       offers.insert(0, "AgentB", row["AgentB"])
       offers.insert(0, "AgentA", row["AgentA"])

       datasets.append(offers)

   dataset = pd.concat(datasets, ignore_index=True)
   dataset.to_csv("offers_dataset.csv", index=False)

Each row is an offer with its round, time, the offering agent (``Session.Who``), the utilities for both agents, the
offered bid (``Session.BidContent``) and the estimation errors of the Bayesian model at that moment.

.. tip::

   For a dataset from the perspective of a single agent (e.g., to train a Reinforcement Learning agent), use the
   ``OneVsAll`` pairing scheme: only the first agent negotiates with the others.

Replay: evaluate new models on old negotiations
-----------------------------------------------

Running a tournament again to evaluate a new opponent model or logger is expensive, and the agents may not behave
identically. Instead, **replay** the finished tournament: the offers are read from the session logs, the opponent
models receive them at the same negotiation times, and the loggers regenerate the logs.

The replay regenerates the logs in ``result_dir``, so copy the original results first and replay the copy:

.. code-block:: console

   # Windows: Copy-Item -Recurse results\quickstart results\quickstart_replay
   cp -r results/quickstart results/quickstart_replay
   python run.py tournament_configurations/quickstart.yaml --result-dir results/quickstart_replay --replay \
       --estimators BayesianOpponentModel CUHKOpponentModel StepwiseCOMBOpponentModel ConflictBasedOpponentModel

Keep ``agents``, ``domains``, ``repeat``, the deadlines and ``log_format`` the same as in the original tournament.

Continue an interrupted tournament
----------------------------------

If a long tournament stops (e.g., a crash or a reboot), you do not need to start from scratch:

.. code-block:: console

   python run.py tournament_configurations/my_tournament.yaml --continue

The completed sessions are read from the tournament log, and only the missing ones are run.
