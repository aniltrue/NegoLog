Running NegoLog from Python
===========================

``run.py`` and the Web UI are thin wrappers around the ``nenv`` library. You can run tournaments and single sessions
from your own scripts, e.g., to automate experiments or to integrate NegoLog into a training loop.

Running a tournament
--------------------

Create a validated :class:`~nenv.utils.TournamentConfig.TournamentConfig` from a dictionary (the same fields as the
YAML file) with :func:`~nenv.utils.TournamentConfig.load_tournament_config`, and run a
:class:`~nenv.Tournament.Tournament`:

.. code-block:: python

   import nenv
   from nenv.utils.TournamentConfig import load_tournament_config

   configuration = load_tournament_config({
       "agents": ["BoulwareAgent", "ConcederAgent", "HardHeaded"],
       "domains": ["NoNoise_S_OppMed_BalZero_2", "S_OppMed_BalMed_1"],
       "deadline_round": 100,
       "estimators": ["ClassicFrequencyOpponentModel"],
       "loggers": ["BidSpaceLogger", "TournamentSummaryLogger", "EstimatorOnlyFinalMetricLogger"],
       "result_dir": "results/from_python",
       "seed": 42,
   })

   nenv.utils.set_drawing_format(configuration.drawing_format)

   tournament = nenv.Tournament(configuration)
   tournament.run()

.. important::

   Call ``nenv.utils.set_drawing_format`` before running a tournament with loggers that draw graphs, as ``run.py``
   does.

``load_tournament_config`` also accepts a YAML file path, and the values in ``overrides`` replace the ones in the
file:

.. code-block:: python

   configuration = load_tournament_config("tournament_configurations/quickstart.yaml",
                                          overrides={"repeat": 2, "result_dir": "results/quickstart_r2"})

Instead of class names, you can also give the classes themselves, e.g., ``"agents": [MyAgent, BoulwareAgent]``.

Running parameter sweeps
~~~~~~~~~~~~~~~~~~~~~~~~

Since the configuration is a dictionary, experiments can be generated in a loop:

.. code-block:: python

   import nenv
   from nenv.utils.TournamentConfig import load_tournament_config

   for deadline in [20, 50, 100]:
       configuration = load_tournament_config("tournament_configurations/quickstart.yaml", overrides={
           "deadline_round": deadline,
           "result_dir": f"results/deadline_{deadline}",
       })

       nenv.utils.set_drawing_format(configuration.drawing_format)
       nenv.Tournament(configuration).run()

Running a single session
------------------------

:class:`~nenv.SessionManager.SessionManager` runs one negotiation between two agent classes in a domain:

.. code-block:: python

   import os

   from agents import BoulwareAgent, HardHeaded
   from nenv import SessionManager
   from nenv.logger import BidSpaceLogger
   from opponent_models import BayesianOpponentModel

   os.makedirs("results/single_session", exist_ok=True)

   session_manager = SessionManager(BoulwareAgent, HardHeaded, "NoNoise_S_OppMed_BalZero_2",
                                    deadline_time=None, deadline_round=100,
                                    estimators=[BayesianOpponentModel],
                                    loggers=[BidSpaceLogger("results/single_session")])

   result = session_manager.run("results/single_session/Boulware_HardHeaded_DomainNoNoise_S_OppMed_BalZero_2.csv")

   print(result["TournamentResults"]["Result"],
         result["TournamentResults"]["AgentAUtility"],
         result["TournamentResults"]["AgentBUtility"])

``run`` saves the session log into the given path and returns the final row (the row that a tournament would append
to its log). The agents are available as ``session_manager.agentA`` and ``session_manager.agentB`` after the
session, e.g., to inspect their opponent models:

.. code-block:: python

   estimator = session_manager.agentA.estimators[0]
   print(estimator.calculate_error(session_manager.agentB.preference))

For a repeated negotiation, give a storage directory via ``storage_dir`` (e.g.,
``storage_dir="agent_storage/my_study"``). Then, the agents get the opponent name and their own directories in it
(``<storage_dir>/<agent name>/``), as in a tournament with ``learning: true``. Unlike a tournament, the storage is
never cleaned, so run the sessions with the same directory one after another to learn across them.

Working with preferences and bid spaces
---------------------------------------

The core classes are useful on their own, e.g., to analyze a domain:

.. code-block:: python

   from nenv import BidSpace, domain_loader

   preference_a, preference_b = domain_loader("S_OppMed_BalMed_1")
   bid_space = BidSpace(preference_a, preference_b)

   print("Bids:", len(preference_a.bids))
   print("Pareto frontier:", len(bid_space.pareto))
   print("Nash point:", bid_space.nash_point)
   print("Kalai point:", bid_space.kalai_point)
   print("Opposition:", bid_space.calculate_opposition())

   # Utilities of all bids for both agents, calculated via matrix multiplication
   utilities_a, utilities_b = bid_space.vectorized_utilities

See the :doc:`../api/index` for all classes and methods.
