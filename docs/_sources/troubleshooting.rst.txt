Troubleshooting
===============

Installation
------------

**No supported Python is found.**
   NegoLog requires Python 3.11, 3.12 or 3.13. Install Python 3.12, or run the install script with
   ``--install-python`` (``-InstallPython`` on Windows). Open a new terminal after installing Python.

**"Could not create the virtual environment" on Ubuntu/Debian.**
   Install the ``venv`` module: ``sudo apt install python3.12-venv``.

**``ModuleNotFoundError`` (e.g., ``nenv`` or ``numpy``).**
   Activate the environment (``source .venv/bin/activate`` or ``.\.venv\Scripts\Activate.ps1``) and run the commands
   from the repository root. Check the interpreter with ``python -c "import sys; print(sys.executable)"``.

**PowerShell refuses to run ``Activate.ps1``.**
   Use the interpreter of the environment directly: ``.\.venv\Scripts\python.exe run.py ...``.

**An environment created for NegoLog 1.0.2 (Python 3.10) does not work.**
   Rebuild it: ``./install.sh --recreate`` or ``.\install.ps1 -Recreate``.

Configuration
-------------

**Unknown field, invalid class name or import error.**
   Use the exact class names in :doc:`user_guide/components` (e.g., ``ConcederAgent``, not ``Conceder``). Your own
   components need their full import path (e.g., ``my_agent.MyAgent``), and the module must be importable from the
   repository root.

**"At least one deadline must be specified."**
   Set ``deadline_round`` or ``deadline_time`` (or both).

**"Use at least two different agents or enable self_negotiation."**
   Add another agent, or set ``self_negotiation: true``.

**Domain cannot be found.**
   ``domains: ["X"]`` requires ``domains/domainX/`` (or ``domains/<namespace>/domainX/``) with ``profileA.json``,
   ``profileB.json`` and ``specs.json``. A namespace (e.g., ``"Human"``) must contain at least one domain. Quote the
   domain names in YAML.

**A logger requires another logger.**
   Some loggers depend on others, e.g., ``TournamentSummaryLogger`` requires ``BidSpaceLogger``. Add the required
   logger to ``loggers``. See :doc:`user_guide/components`.

Running
-------

**My previous results are deleted.**
   A tournament deletes its ``result_dir`` before starting (``clean_result_dir: true``). Use a different
   ``result_dir`` for each experiment.

**The tournament asks "Do you want to continue? (Y/N)".**
   ``clean_result_dir`` is ``false`` and ``result_dir`` is not empty. Answer in the console, or use another
   ``result_dir``.

**A session ends with ``Error`` or ``TimedOut``.**
   ``Error`` means that an agent raised an exception or made an invalid action (e.g., accepting without a received
   offer); ``TimedOut`` means that an agent did not respond in time. ``Who`` in the tournament log tells which agent.
   A call of an agent is killed after 600 seconds, or at most 5 seconds after the deadline if it is time-based.
   The exception is printed in the terminal. ``Failure`` is not an error: the deadline was reached without an
   agreement.

**The tournament is slow.**
   The cost grows with the number of sessions, the domain size and the loggers. Start with small domains, prefer
   ``EstimatorOnlyFinalMetricLogger`` to ``EstimatorMetricLogger``, avoid ``EstimatedParetoLogger`` on large
   domains, and use ``n_worker`` to run the sessions in parallel.

**The tournament stopped in the middle.**
   Run the same command with ``--continue``; only the missing sessions are run.

**The logs are hard to read in a spreadsheet application.**
   The CSV logs have two header rows (namespace and column). If all columns appear in a single cell, set
   ``log_format: CSV-Semicolon``. Set ``log_format: Excel`` for a sheet per namespace, or load the logs with
   ``LogTable.load(path, "CSV")`` (see :doc:`user_guide/results`).

Web UI
------

**Port 5000 is in use.**
   Run ``python app.py -p 5001`` and open http://127.0.0.1:5001.

**The page is blank, or the requests are rejected.**
   Run ``python app.py`` from the repository root and open the address printed in the terminal (``127.0.0.1``). Do
   not open ``web_framework/index.html`` directly.

**Another tournament is running.**
   The Web UI runs one tournament at a time. Wait until it finishes.

Reporting an issue
------------------

If the problem persists, `open an issue <https://github.com/aniltrue/NegoLog/issues>`_ with the command, the
complete error message, your operating system, Python version, NegoLog version and a minimal configuration.
