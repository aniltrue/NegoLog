Tournament Configuration
========================

A tournament is configured by a `YAML <https://yaml.org/>`_ file and run with ``run.py``:

.. code-block:: console

   python run.py tournament_configurations/my_tournament.yaml

The same configuration can be created and run in the :doc:`web_ui`. The YAML files, the command-line arguments and
the Web UI are validated in the same way: an unknown field, an invalid class name or an invalid value stops the
tournament with a message before any result is written.

A complete example
------------------

``tournament_configurations/tournament_example.yaml`` explains each field with comments:

.. literalinclude:: ../../tournament_configurations/tournament_example.yaml
   :language: yaml

Fields
------

.. list-table::
   :header-rows: 1
   :widths: 22 18 60

   * - Field
     - Default
     - Description
   * - ``agents``
     - *required*
     - Class names of the agents (see :doc:`components`), or full import paths of your own classes (e.g.,
       ``my_agents.MyAgent``).
   * - ``domains``
     - ``[]``
     - Domain names in the ``domains/`` directory, e.g., ``["S_OppLow_BalLow_1"]`` for
       ``domains/Small/domainS_OppLow_BalLow_1``. Quote the names so that YAML does not read them as numbers. A
       namespace (e.g., ``"Bundles/Small"``) adds all its domains, including its sub-namespaces (see
       :ref:`namespaces`). Either ``domains`` or ``bundle`` must be given.
   * - ``bundle``
     - ``null``
     - Domain bundle generated when the tournament starts (see :ref:`generate-domains-for-a-tournament`), given as a
       mapping or a path to a bundle (YAML) file, instead of ``domains``. Without a ``namespace``, the domains are
       placed into the namespace of the tournament name (the last folder of ``result_dir``).
   * - ``deadline_round``
     - ``null``
     - Round-based deadline (positive integer).
   * - ``deadline_time``
     - ``null``
     - Time-based deadline in seconds. At least one deadline is required; with both, the session ends when either
       is reached.
   * - ``estimators``
     - ``[]``
     - Class names or import paths of the opponent models to evaluate.
   * - ``loggers``
     - ``[]``
     - Class names or import paths of the loggers.
   * - ``pairing_scheme``
     - ``RoundRobin``
     - Which agents negotiate with each other: ``RoundRobin``, ``OneVsAll`` or the import path of your own scheme.
   * - ``self_negotiation``
     - ``false``
     - Whether an agent also negotiates with itself.
   * - ``repeat``
     - ``1``
     - Number of times each negotiation is repeated.
   * - ``learning``
     - ``false``
     - Whether the agents can learn across the sessions (i.e., repeated negotiation). Each agent gets the opponent
       name and its own storage directory. See :ref:`learning-across-sessions`.
   * - ``result_dir``
     - ``results/``
     - Directory of the results.
   * - ``clean_result_dir``
     - ``true``
     - Whether ``result_dir`` is deleted before the tournament. If ``false`` and the directory is not empty, you are
       asked to confirm in the console, so ``false`` is not recommended for the Web UI.
   * - ``seed``
     - ``null``
     - Random seed for Python ``random`` and NumPy. Each session has its own seed generated from it, so the results
       do not depend on the order of the sessions.
   * - ``shuffle``
     - ``false``
     - Whether the order of the sessions is shuffled.
   * - ``drawing_format``
     - ``matplotlib-PNG``
     - Format of the graphs: ``matplotlib-PNG``, ``matplotlib-SVG`` or ``plotly`` (interactive HTML).
   * - ``log_format``
     - ``CSV``
     - Format of the logs: ``CSV`` (default), ``CSV-Semicolon``, ``Parquet`` (fastest) or ``Excel``. See
       :doc:`results`.
   * - ``n_worker``
     - ``1``
     - Number of worker processes to run the sessions in parallel. Negative values count from all threads: ``-1``
       uses all threads, ``-2`` leaves one idle, ``-3`` two (recommended: ``-3`` or ``-4``). See
       `Parallel sessions`_.
   * - ``continue``
     - ``false``
     - Continue an interrupted tournament (usually given as ``--continue``).
   * - ``replay``
     - ``false``
     - Replay a finished tournament from its session logs (usually given as ``--replay``).

The duplicated agents, domains, opponent models and loggers are ignored by keeping the given order.

How many sessions?
------------------

The **pairing scheme** decides which negotiations are run. Both built-in schemes run each pair on both sides (i.e.,
each agent once as AgentA and once as AgentB):

.. list-table::
   :header-rows: 1
   :widths: 20 45 35

   * - Pairing scheme
     - Negotiations
     - Number of sessions
   * - ``RoundRobin``
     - Each agent negotiates with each other agent. The classical ANAC-style tournament.
     - :math:`n (n - 1) \cdot d \cdot r`
   * - ``OneVsAll``
     - Only the first agent in ``agents`` negotiates with each other agent, e.g., to train or evaluate a single agent
       (Reinforcement Learning, data collection).
     - :math:`2 (n - 1) \cdot d \cdot r`

Here, :math:`n` is the number of agents, :math:`d` the number of domains and :math:`r` the number of repetitions.
With ``self_negotiation: true``, ``RoundRobin`` runs :math:`n^2 \cdot d \cdot r` sessions and ``OneVsAll`` adds one
self-negotiation per domain and repetition. You can also write your own scheme
(:doc:`../tutorials/pairing_scheme`).

.. tip::

   Start small. The cost of a tournament grows with the number of sessions, the size of the domains (the bid space
   is enumerated), and the loggers (e.g., ``EstimatorMetricLogger`` evaluates every opponent model at every offer).

Command-line arguments
----------------------

Each field is also an argument of ``run.py``: the underscores become hyphens (``deadline_round`` →
``--deadline-round``), the lists take space-separated values, the booleans use ``--shuffle`` / ``--no-shuffle``, and
``null`` removes a value. The arguments override the YAML file, so you can try a change without editing the file:

.. code-block:: console

   # Change a few settings of an existing configuration
   python run.py tournament_configurations/quickstart.yaml --repeat 3 --result-dir results/quickstart-r3

   # Use a time-based deadline instead of the round-based one
   python run.py tournament_configurations/quickstart.yaml --deadline-round null --deadline-time 30

The YAML file is optional. Without it, at least ``agents``, ``domains`` (or ``bundle``) and a deadline are required:

.. code-block:: console

   python run.py --agents BoulwareAgent ConcederAgent HardHeaded --domains S_OppLow_BalZero_1 S_OppMed_BalLow_1 \
       --deadline-round 100 --estimators ClassicFrequencyOpponentModel \
       --loggers BidSpaceLogger TournamentSummaryLogger

Run ``python run.py --help`` to list all arguments with their descriptions.

.. _generate-domains-for-a-tournament:

Generate domains for a tournament
---------------------------------

Instead of ``domains``, a ``bundle`` generates new domains when the tournament starts. Its fields are the fields of a
domain bundle (see :doc:`../tutorials/domain_generation`), and the generated domains are added to the catalog like
``generate_domains.py`` does:

.. code-block:: yaml

   agents: [BoulwareAgent, ConcederAgent]
   deadline_round: 500
   bundle:
     prefix: Small
     namespace: Bundles/Small
     size_ranges: [[0, 1000], [1000, 10000]]
     opposition_ranges: [[0.0, 0.1], [0.1, 0.2]]
     seed: 42

The bundle can also be a path to a bundle (YAML) file, also via the command line:

.. code-block:: console

   python run.py --agents BoulwareAgent ConcederAgent --deadline-round 100 \
       --bundle domain_generator/bundle_example.yaml
   python run.py --agents BoulwareAgent ConcederAgent --deadline-round 100 --bundle "{size_ranges: [[0, 100]], seed: 1}"

Without a ``namespace``, the domains are placed into the namespace of the tournament name, i.e., the last folder of
``result_dir`` (e.g., ``domains/my_tournament/`` for ``results/my_tournament``); ``namespace: null`` places them
directly into ``domains/``. Each new run generates new domains, numbered after the existing domains of the prefix
(e.g., ``Small5`` after ``Small4``). A domain which cannot be generated is skipped with a warning. ``--continue`` and
``--replay`` do not generate again; they use the domains of the previous run (``domains.xlsx`` in the result
directory).

In the Web UI, click **Domain Bundle** in the *Domains* step of **Tournament > Create** while no domain is selected.
The bundle page is the same as **Domains > Generate bundle**, but **Next** adds the bundle to the configuration
instead of generating it, and an empty namespace means the namespace of the tournament name. **Cancel** returns to
the domains without any change; the *Domains* step shows the bundle, which can be edited or removed to select domains
again.

Continue an interrupted tournament
----------------------------------

The tournament log (``results.csv`` in the default format) is saved after every session. If a tournament stops
(e.g., a crash or ``Ctrl+C``), run the same command with ``--continue``:

.. code-block:: console

   python run.py tournament_configurations/my_tournament.yaml --continue

The result directory is kept, the completed negotiations are read from the tournament log, and only the missing ones
are run before the analysis. Keep the configuration (including ``log_format``) unchanged. Without a tournament log,
a new tournament starts.

Replay a finished tournament
----------------------------

To evaluate a new opponent model or logger on a finished tournament, you do not need to negotiate again. Change
``estimators`` or ``loggers``, and use ``--replay``:

.. code-block:: console

   python run.py tournament_configurations/quickstart.yaml --replay \
       --estimators BayesianOpponentModel StepwiseCOMBOpponentModel

The agents are not run: the offers are read from the session logs in ``sessions/``, and the opponent models receive
each offer at the same negotiation time as in the original session. Then, the session logs and the tournament log are
regenerated with the configured opponent models and loggers. The outcomes that a session log cannot show (``Error``
and ``TimedOut``) are taken from the previous tournament log. A session without a log is run normally with a warning.

Keep ``agents``, ``domains``, ``repeat``, the deadlines and ``log_format`` unchanged. ``--continue`` and
``--replay`` cannot be used together. Since the logs are regenerated, copy the result directory first if you want to
keep the previous logs.

Parallel sessions
-----------------

Set ``n_worker`` to run the sessions in parallel worker processes:

.. code-block:: console

   python run.py tournament_configurations/tournament_example.yaml --n-worker -3

A positive ``n_worker`` is the number of workers. A negative one counts from all threads of the machine: ``-1`` uses
all threads, ``-2`` leaves one thread idle, ``-3`` leaves two threads idle, and so on. With *N* threads, at most
*N* - 1 threads can be left idle (``-N``, i.e., one worker); a lower value warns and uses one worker. The tournament
prints the number of workers and threads (e.g., ``Number of Worker = 18 / 20``).

.. tip::

   We recommend ``-3`` or ``-4``: the idle threads are left to the operating system and the main process, which
   collects the results. ``-1`` is possible, but more workers do not guarantee a speed-up, since the agents and the
   libraries they use (e.g., NumPy, SciPy, scikit-learn, pandas) may run several threads themselves. Thus, one worker
   or a few workers (e.g., 4-8) may be as fast as many.

Each worker has its own agents, opponent models and loggers, so the sessions cannot affect each other. The tournament
log is written by the main process in the completion order of the sessions. Since each session has its own seed, the
results do not depend on this order.

.. warning::

   Busy threads may affect the sessions with a time-based deadline (``deadline_time``), since the agents get less
   CPU time. Prefer round-based deadlines when comparing agents in parallel.

.. _learning-across-sessions:

Learning across sessions
------------------------

In a **repeated negotiation**, an agent negotiates with the same opponents several times and learns from the
previous sessions (e.g., how the opponent concedes), as in the learning tracks of ANAC on GeniusWeb. Enable it via
``learning``:

.. code-block:: console

   python run.py tournament_configurations/my_tournament.yaml --learning --repeat 5

With ``learning: true``:

- ``initiate(opponent_name)`` and ``terminate(is_accepted, opponent_name, t)`` get the **name of the opponent**.
  Otherwise, ``opponent_name`` is ``None``.
- Each agent gets its own **storage directory** in ``self.storage_dir``, i.e.,
  ``agent_storage/<tournament name>/<agent name>/`` in the repository root, where the tournament name is the last
  folder of ``result_dir``. Otherwise, ``self.storage_dir`` is ``None``. The agent objects are created for each
  session, so only the files in this directory are kept between the sessions.

The storage of the tournament (``agent_storage/<tournament name>/``) is **deleted when the tournament starts**, so each
tournament starts without any learned data. ``--continue`` and ``--replay`` keep it: a continued tournament goes on
with what the agents have learned. The storages of the other tournaments are not changed.

.. note::

   What an agent learns depends on the order of its sessions. Keep ``seed`` fixed to get the same order with
   ``shuffle: true``. The parallel workers (``n_worker``) run the sessions of an agent at the same time, so the
   agents may read and write their storage concurrently; use ``n_worker: 1`` unless your agent handles it.

The built-in agents ``Rubick``, ``LuckyAgent2022``, ``DreamTeam109Agent``, ``ChargingBoul``, ``ExploitAgent`` and
``AntHeartAgent`` learn across sessions as in their competitions (ANAC 2017 Repeated Multilateral Negotiation League,
and ANAC 2022 and 2023 Automated Negotiation League). See :doc:`../tutorials/learning_agent` to develop an agent which
learns across sessions.

Reproducibility
---------------

The ``seed`` controls the Python and NumPy random generators of the framework and each session. The built-in agents
take the seeds of their own random generators from them, so a seeded tournament with a round-based deadline gives the
same results. Your own agents, opponent models and loggers should also take all randomness from ``random`` or
``numpy.random``, or from a generator seeded by them (e.g., ``random.Random(random.getrandbits(64))``), never from an
unseeded generator (see :doc:`../tutorials/first_agent`). A time-based deadline depends on the speed of the machine.
To reproduce or report an experiment, keep the following with the results:

- The configuration file and the NegoLog version (e.g., ``git rev-parse HEAD``).
- The domains (profiles) used in the tournament.
- The Python and dependency versions (``python --version`` and ``python -m pip freeze``).
