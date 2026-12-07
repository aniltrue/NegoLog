Installation
============

NegoLog requires **Python 3.11, 3.12 or 3.13**; Python 3.12 is recommended. It is tested on Windows, Linux and
macOS. The installation needs internet access to download the dependencies; NegoLog itself runs locally on the CPU.

1. Get the code
---------------

.. code-block:: console

   git clone https://github.com/aniltrue/NegoLog.git
   cd NegoLog

Alternatively, download the repository as a ZIP file from `GitHub <https://github.com/aniltrue/NegoLog>`_ and
extract it. All commands in this documentation are run from the repository root.

2. Install the dependencies
---------------------------

The install scripts find a supported Python version (3.12 first), create a virtual environment (``.venv``) in the
repository, and install NegoLog with its dependencies into it. Running a script again updates the environment.

**macOS / Linux**

.. code-block:: console

   ./install.sh
   source .venv/bin/activate

**Windows (PowerShell)**

.. code-block:: powershell

   powershell -ExecutionPolicy Bypass -File .\install.ps1
   .\.venv\Scripts\Activate.ps1

Both scripts accept the same options:

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - ``install.sh`` / ``install.ps1``
     - Effect
   * - ``--dev`` / ``-Dev``
     - Also install the test tools (``pytest``).
   * - ``--docs`` / ``-Docs``
     - Also install the documentation tools (Sphinx).
   * - ``--python 3.11`` / ``-Python 3.11``
     - Use a specific supported Python version.
   * - ``--recreate`` / ``-Recreate``
     - Delete and rebuild an existing ``.venv`` (e.g., after upgrading from 1.0.2).
   * - ``--install-python`` / ``-InstallPython``
     - Install Python 3.12 if no supported version is found (``winget`` on Windows, Homebrew on macOS, ``apt`` on
       Ubuntu/Debian, ``dnf`` on Fedora).

.. tip::

   If PowerShell blocks the activation script, you do not need to change the execution policy. Use the interpreter
   of the environment directly, e.g., ``.\.venv\Scripts\python.exe run.py ...``.

Manual installation
~~~~~~~~~~~~~~~~~~~

You can also create the environment yourself. All dependencies are declared in ``pyproject.toml``; the runtime
dependencies are also listed in ``requirements.txt``.

.. code-block:: console

   python3.12 -m venv .venv
   source .venv/bin/activate            # Windows: .\.venv\Scripts\Activate.ps1
   python -m pip install -e .           # ".[dev]" adds the test tools, ".[docs]" the documentation tools

The editable install (``-e``) keeps the repository as the source, so the changes in your agents or in ``nenv`` take
effect without reinstalling.

3. Check the installation
-------------------------

.. code-block:: console

   python -c "import nenv, sys; print(sys.version); print(nenv.__file__)"

The printed Python version should be 3.11 or newer, and the path should point to the ``nenv`` folder of your
repository. Then, run your first tournament in :doc:`quickstart`.

Running the tests
-----------------

With the ``dev`` extra installed:

.. code-block:: console

   python -m pytest -q tests

.. _optional-sources:

Web UI and documentation sources (optional)
-------------------------------------------

The built Web UI (``web_framework/``) and the built documentation (``docs/``) are part of the repository, so Node.js
and Sphinx are not needed to use NegoLog. Their sources are kept in two separate public repositories, linked as
optional Git submodules that are not downloaded by default:

.. list-table::
   :header-rows: 1
   :widths: 15 30 55

   * - Folder
     - Repository
     - Content
   * - ``frontend/``
     - `NegoLog-frontend <https://github.com/aniltrue/NegoLog-frontend>`_
     - React source of the Web UI (built into ``web_framework/``)
   * - ``docs_src/``
     - `NegoLog-docs <https://github.com/aniltrue/NegoLog-docs>`_
     - Sphinx source of the documentation (built into ``docs/``)

Download them in the cloned repository only to change the interface or the documentation:

.. code-block:: console

   git submodule update --init --checkout frontend docs_src    # or only one of them

``git clone --recurse-submodules`` and ``git submodule update --init`` skip them, and a ZIP download from GitHub does
not contain them. The ``README.md`` of each folder explains the build and the tests; the Web UI source also has a
guide for public or shared hosting (``frontend/DEPLOYMENT.md``) and guidance for AI coding assistants
(``frontend/AGENTS.md``).
