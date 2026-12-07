Web UI
======

NegoLog has a local Web UI to create domains and tournament configurations, run tournaments and monitor them.
Start the server from the repository root:

.. code-block:: console

   python app.py

and open http://127.0.0.1:5000 in your browser. To use another port:

.. code-block:: console

   python app.py -p 5001

The interface is already built and bundled in ``web_framework/``, so Node.js is not needed. Stop the server with
``Ctrl+C``. The React source of the interface is needed only to change it; see :ref:`optional-sources`.

Pages
-----

The navigation bar at the top reaches every page; the home page gives the same shortcuts.

.. list-table::
   :header-rows: 1
   :widths: 28 72

   * - Page
     - Description
   * - **Tournament > Create**
     - Creates a tournament configuration in five steps: agents, domains, loggers, opponent models and settings.
       Move the components between the lists by drag & drop, double-click or the arrow buttons, and filter the pool
       by name. Your own components can be added by their import paths. The dependencies of the loggers are added
       automatically. Instead of selecting domains, a domain bundle can be added, so its domains are generated when
       the tournament starts (see :doc:`configuration`).
   * - **Tournament > Run**
     - Lists the tournament configurations in ``tournament_configurations/`` with a summary of the selected one.
       **Run** it, or **Edit** it in the creation steps. If its result directory already has results, **Continue**
       and **Replay** are also available (see :doc:`configuration`).
   * - **Tournament > Monitor**
     - Shows the progress of the tournaments, and opens their result directories.
   * - **Domains > Show**
     - Lists the domains with their information (search, sort and select them). The namespace tree filters the
       domains by their namespaces. Show the profiles and the bid space, edit the profiles, remove domains, or use a
       domain as a template for the generator.
   * - **Domains > Generate**
     - Generates random domains with the desired constraints (e.g., opposition and balance score). See
       :doc:`domains`.
   * - **Domains > Generate bundle**
     - Generates a domain bundle, i.e., a domain for each combination of the given size, opposition, balance score
       and value utility ranges. See :doc:`/tutorials/domain_generation`.
   * - **Domains > Create manually**
     - Defines the issues and values of a new domain, then its issue weights, value utilities and reservation bid.

The configurations created in the Web UI are saved as YAML files in ``tournament_configurations/``, so they can also
be run via ``run.py``.

Help tips and theme
-------------------

The :guilabel:`?` icons next to the fields, table columns and components show a short explanation when you hover over
or focus them, e.g., what *opposition* means or how an agent negotiates. The help tips of the agents, opponent models,
loggers and pairing schemes are the first paragraphs of their class docstrings, also for your own components; a
component without a docstring has no help tip. The moon/sun icon in the navigation bar switches between the light and
dark themes.

Web API
-------

The Web UI uses a local JSON API under ``/api``, so the same requests can also be sent by scripts (from the same
machine). The server is the ``api`` package: its routes are grouped as Flask blueprints in ``api/routes/``, and each
request and response is described by a Pydantic schema in ``api/schemas/``. Invalid requests are rejected with status
``400`` and ``{"error": true, "errorMessage": "..."}``.

.. list-table::
   :header-rows: 1
   :widths: 45 55

   * - Endpoint
     - Description
   * - ``GET /api/agents``, ``/api/loggers``, ``/api/opponent-models``, ``/api/pairing-schemes``
     - Built-in components (with the logger dependencies and the docstring descriptions).
   * - ``POST /api/<components>/check`` ``{"path": ...}``
     - Loads your own component class by its import path and returns its docstring description.
   * - ``GET`` / ``POST`` / ``DELETE /api/configurations``
     - Lists, saves (``{"config": {...}}``) or removes (``{"name": ...}``) tournament configurations.
   * - ``GET`` / ``POST`` / ``DELETE /api/tournaments``
     - Lists the tournaments started from the Web UI, starts one (``{"path": ..., "continue": false, "replay":
       false}``) or stops it (``{"path": ...}``).
   * - ``GET`` / ``POST`` / ``DELETE /api/domains``
     - Lists the domains (with their ``Namespace``), creates a domain manually (with an optional ``namespace``) or
       removes domains (``{"domainNames": [...]}``).
   * - ``POST /api/domains/generate``
     - Generates random domains with the given constraints, in the optional ``Namespace``.
   * - ``POST /api/domains/bundle``
     - Generates a domain bundle given with the keys of its YAML file (e.g., ``opposition_ranges``), and returns the
       generated domains and the names of the skipped ones (``failed``).
   * - ``GET /api/domains/<name>/profiles``, ``GET /api/domains/<name>/bid-space``
     - Profiles and specifications, and the bid space image of a domain.
   * - ``POST /api/domains/<name>/preview``, ``PUT /api/domains/<name>``
     - Previews or saves the edited profiles of a domain.
   * - ``POST /api/folders/open``
     - Opens a domain or result folder in the file manager.

Notes
-----

- The Web UI is a local research tool: it accepts the requests only from the loopback address (``127.0.0.1``) and its
  own origin. Do not expose it to a network. A public or shared deployment (e.g., for a lab or a course) needs a login,
  user roles, a database, per-user folders and more; download the Web UI source (``frontend/``, see
  :ref:`optional-sources`) and read its
  `DEPLOYMENT.md <https://github.com/aniltrue/NegoLog-frontend/blob/HEAD/DEPLOYMENT.md>`_ first.
- To change the interface, download the Web UI source and follow its
  `README.md <https://github.com/aniltrue/NegoLog-frontend/blob/HEAD/README.md>`_: development server, structure, and
  the tests that every change must pass. AI coding assistants find their guidance in its ``AGENTS.md``.
- Only one tournament can run at a time. Wait until it finishes before starting another one or changing the domains.
- Use ``clean_result_dir: true`` in the configurations run from the Web UI; otherwise, the confirmation question is
  asked in the console where ``app.py`` runs.
- The custom components given by import paths are Python code executed by the server. Use only trusted code.
- Keep the terminal open: the Python errors are printed there.
