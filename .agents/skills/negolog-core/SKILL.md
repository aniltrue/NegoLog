---
name: negolog-core
description: Develop NegoLog itself - new framework features or changes and bug fixes in nenv/ (Session, SessionManager, Tournament, Preference, Bid, BidSpace, base classes of agents / opponent models / loggers, LogTable, TournamentConfig, pairing schemes, replay, parallel sessions, domain generator) - with the project's code, docstring and typing style, test-first (TDD) and with the knowledge graph. Use whenever a task changes the framework rather than a user's own agent, opponent model or logger, and when the user asks how the core code or its tests are organized.
---

# NegoLog core development

Use together with `negolog` (API, protocol) and `negolog-graph` (what depends on what). For a user's own agent,
opponent model or logger use `negolog-agent`, `negolog-opponent-model`, `negolog-logger` instead.

By default (unless the user says otherwise) every core change ends with new or updated tests, a green full suite and
a rebuilt graph - see `AGENTS.md`, "Tests and graph after changes". Run everything with the Python environment where
NegoLog is installed (`pip install -e ".[dev]"` + `requirements.txt`, e.g. the project's `.venv`); another
environment on `PATH` gives misleading errors.

## Workflow

1. **Understand the current design.** `graphify explain "<Class>"` / `graphify affected "<Class>"`
   (`--graph .agents/graph/negolog.json`), then read the code and its tests. Run those tests once before changing
   anything, so the starting state is known.
2. **Agree on the design** when it is not a plain bug fix: a few lines on what changes, which public API is touched,
   and the alternative you rejected. Ask before changing a definition (e.g. a metric, the protocol, a log format) or
   anything that breaks users' components.
3. **Test first, then decide what stays** - every change is tested (TDD), but decide which tests are permanent
   (general, for features and large changes) and which are temporary (written, run and deleted; default for small
   changes, together with the updated general tests). Both can be needed:
   [references/testing.md](references/testing.md) (which tests stay, TDD cycle, test map, fixtures, rules).
4. **Write in the project's style**: [references/style.md](references/style.md) (code, docstrings, typing, comments).
5. **Whole suite**: `python -m pytest -q tests`; every failure goes into the report by name.
6. **Graph**: `python .agents/graph/build_graph.py`. A new technique or built-in component also goes into
   `TECHNIQUES` in `build_graph.py` and `negolog/references/strategies.md`.
7. **Documentation**: an entry in `CHANGELOG.md` (with a migration note if behaviour or results change); update the
   pages in `docs_src/` (`api/*.rst` lists modules explicitly) and rebuild `docs/`. If `docs_src/` is empty,
   download it first ([Web UI and documentation sources](#web-ui-and-documentation-sources)).
8. **Report**: what changed and why, tests added / updated, suite result, graph and docs updated or not.

## Example extensions

Design guides for new settings - other pairings, partial self-preference, multilateral, text exchange, partial
offers, emotions, repeated negotiation with history, discounting, multi-bid offers - with the touch points, the
built-in agents to adapt and the literature: [examples/README.md](examples/README.md). Read the matching one before
designing such a feature, and ask its open questions.

## Web UI and documentation sources

`frontend/` (React source of the Web UI, built into `web_framework/`) and `docs_src/` (Sphinx source, built into
`docs/`) are separate public repositories ([NegoLog-frontend](https://github.com/aniltrue/NegoLog-frontend), [NegoLog-docs](https://github.com/aniltrue/NegoLog-docs)),
linked as optional Git submodules that are not downloaded by default. An empty or missing folder means it was not
downloaded. Download one only when the task changes it (a documentation page, a Web UI page, the Web API used by the
interface):

```bash
git submodule update --init --checkout docs_src     # documentation source
git submodule update --init --checkout frontend     # Web UI source (needs Node.js, see frontend/README.md)
# Without .gitmodules (e.g. a ZIP download), clone them into place instead:
git clone https://github.com/aniltrue/NegoLog-docs.git docs_src
git clone https://github.com/aniltrue/NegoLog-frontend.git frontend
```

- Documentation: `python -m sphinx -b html -d build/doctrees docs_src docs` (needs the `docs` extra).
- Web UI: follow `frontend/AGENTS.md` and its skill `negolog-frontend` (`frontend/.agents/skills/`: structure, rules,
  Vitest tests); `npm install`, `npm test` and `npm run build` in `frontend/` (writes `web_framework/`), then
  `python -m pytest tests/test_web.py`. An API change touches both sides: `api/` + `tests/test_web.py` here,
  `src/api/index.js` + its page test there.
- A source change belongs to its own repository; NegoLog gets the rebuilt `docs/` / `web_framework/` and the updated
  submodule pointer.

## Rules for the core

- **Only on request**: change `nenv/` and the built-in components only when the user asks for a core change; a user's
  own component never needs one (if it seems to, propose the core change first).
- **Users extend NegoLog.** They subclass `AbstractAgent`, `AbstractOpponentModel`, `AbstractLogger` and pairing
  schemes in their own modules. Keep these contracts (method names, arguments, call order, row formats) stable; a
  breaking change needs the user's approval and a migration note.
- **Agents never override `__init__`**: the framework constructs them with `(preference, session_time, estimators)`,
  sets `storage_dir`, then calls `initiate(opponent_name)`. Opponent models and loggers may use their constructors.
- **Parallel sessions**: session callbacks run in worker processes, `on_tournament_end` in the main process; nothing
  set in a worker reaches the main process except through the returned rows or the session data files.
- **Results must stay reproducible**: keep the per-session seeding, the log file names and columns; a change that
  changes the results of the built-in agents goes into the CHANGELOG.
- **Generality**: no assumptions about the set of components or domains (users add their own); no hard-coded paths;
  a tournament deletes its `result_dir`, so never point it at existing data.
- **Minimal and local changes**: change what the task needs, in the method where it belongs; no unrelated refactors,
  no new helper modules or caches unless needed.
- Component tooltips in the Web UI come from the first paragraph of each class's own docstring - no frontend change is
  needed for new components.
