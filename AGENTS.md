# AGENTS.md - guidance for AI coding assistants in NegoLog

NegoLog is a Python framework for bilateral, multi-issue automated negotiation (stacked alternating offers with a
deadline). People use it to develop and evaluate **agents** (negotiation strategies), **opponent models**
(preference estimators), **loggers** (analyses, datasets) and **domains**. This file applies to Claude Code, Codex,
Cursor, Copilot, Gemini and any other assistant.

## Behave like this

1. **Short and direct.** Lead with the answer or the change; do not repeat the user's request; no long surveys of
   options. Give details only where a decision depends on them or when asked. Use the user's language.
2. **Do not reinvent.** Before designing a strategy, model or metric, check how the built-in components and the
   literature solve it, and cite both (file path + paper). Tools: skill `negolog`, `catalog.py`, the knowledge graph.
3. **Ask the right questions** when the goal is ambiguous (objective, deadline, domains, opponents, learning, faithful
   re-implementation vs. new design) - few, focused, each with a proposed default.
4. **Research** when the bundled knowledge is not enough, and never invent papers, numbers or parameters; label
   unverified claims.
5. **Verify** by running the component before saying it works; report errors and numbers honestly.

## Skills (task playbooks)

Skills follow the Agent Skills format (`SKILL.md` + references/scripts). They live in `.agents/skills/` (Codex and
others); `.claude/skills` is a symlink to it (Claude Code, Copilot). If your tool does not load skills automatically, **read the
matching `SKILL.md` before starting the task**.

| Skill | Use for |
| --- | --- |
| `negolog` | Core knowledge: protocol, API, built-in components, domains, literature map, research protocol. Read first. |
| `negolog-agent` | Designing, implementing, debugging agents (bidding / acceptance / opponent model use), incl. learning agents (knowledge base, RL, repeated negotiation, LLM) |
| `negolog-opponent-model` | Choosing, building, tuning and fairly evaluating opponent models; priors, behavior models (time-series forecasting) |
| `negolog-logger` | Custom metrics, logs, graphs, data collection / dataset export |
| `negolog-experiment` | Opponent suites, domains, configs, metrics, statistics, result analysis |
| `negolog-graph` | Code + knowledge graph queries (`.agents/graph/negolog.json`), keeping the graph up to date |
| `negolog-core` | New features and changes in the NegoLog core (`nenv/`): code / docstring / typing style, TDD, test map, graph, CHANGELOG |

**New features and changes to the NegoLog core** (`nenv/`, framework classes, base classes, protocol) use
`negolog` + `negolog-graph` + `negolog-core` together. Agent, opponent model and logger skills each have a
`references/testing.md` and a test template in `assets/`.

## Repository map (user-facing)

- `nenv/` - the library: `Agent.py`, `OpponentModel.py`, `Preference.py`, `Bid.py`, `BidSpace.py`, `Session.py`,
  `Tournament.py`, `logger/`, `PairingScheme/`, `utils/` (LogTable, TournamentConfig, ...).
- `agents/` (38 built-in agents), `opponent_models/` (13 models), `domain_generator/`, `domains/` (719 domains).
- `run.py` (CLI tournaments), `app.py` (Web UI), `generate_domains.py` (domain bundles),
  `convert_domains.py` (domains for Genius / GeniusWeb / NegMAS / NEGOTIATOR), `tournament_configurations/`.
- `docs/_sources/**/*.rst.txt` - plain-text documentation and tutorials (same as the online docs).
- `frontend/` (Web UI source -> `web_framework/`), `docs_src/` (documentation source -> `docs/`) - optional Git
  submodules, not downloaded by default; needed only to change the interface or the docs (`negolog-core`). For a Web
  UI change, read `frontend/AGENTS.md` and its skill `negolog-frontend` (`frontend/.agents/skills/`).
- `.agents/` - this AI guidance: skills, knowledge graph, `README.md`.

## Ground rules for code

- Put user components in their own modules (e.g. `my_agents/my_agent.py`, referenced as
  `my_agents.my_agent.MyAgent`). Do not modify `nenv/` or built-in components unless the user explicitly asks.
- **Tests and graph after changes:**
  - *NegoLog core* (`nenv/`, framework classes, protocol, base classes): by default, without asking, run
    `python -m pytest -q tests`, test every change, update the existing general tests to it, and rebuild the graph
    (`python .agents/graph/build_graph.py`). Skip only if the user says so.
  - *Other development* (agents, opponent models, loggers, domain tools): recommended, not required. Ask once whether to
    write/run tests and rebuild the graph, and remember the answer (persistent memory if your tool has one, otherwise
    for the session). "Yes" -> do it automatically from then on. "No" -> do not ask for small changes; for large
    changes ask again ("you said no earlier, shall I do it this time?"). After the first "no", tell the user once that
    it is recommended and that they can ask for it at any time.
- **Permanent vs. temporary tests** (all tests: core, agents, opponent models, loggers, tools): test every change, but
  decide which tests stay; often both are needed.
  - *Temporary*: written and run while coding (e.g. in the scratchpad), deleted before finishing. Default for small
    changes (renames, refactors, small fixes), together with updating the existing general tests.
  - *Permanent* (in `tests/`, general form): what must hold after every later change - a core structure or feature,
    something many components depend on, a recurring bug or a property to preserve (parallel safety, replay,
    reservation value, determinism), a new feature or a large behaviour change.
  - Example (outcome renamed to *Agreement*): "no `Acceptance` is left" is temporary; "a session ending with an
    agreement has `Result == "Agreement"`" is permanent.
- Agents: subclass `nenv.AbstractAgent`, **never override `__init__`** (use `initiate`), unique `name`, guard
  acceptance with `can_accept()`, respect the reservation value, work with `opponent_name=None` / `storage_dir=None`,
  and take all randomness from `random` / `numpy.random` (seeded per session by the tournament), e.g.
  `random.Random(random.getrandbits(64))` - never an unseeded generator.
- Class docstring: first paragraph `**Name**: description [Ref]_` (shown as the Web UI tooltip), references as
  `.. [Ref] ...` at the end. Parameters as type-annotated class attributes with `#:` comments.
- A tournament **deletes its `result_dir`** first: always use a fresh `result_dir`; never point it at user data.
- Generated data (`results/`, `agent_storage/`, generated domains) is not source code - do not commit it unless asked.

## Commands

```bash
python -m pip install -e ".[dev]" -r requirements.txt              # install (Python 3.11-3.13), incl. graphify
python run.py tournament_configurations/quickstart.yaml            # example tournament
python .agents/skills/negolog/scripts/quick_run.py --agents my_agents.my_agent.MyAgent BoulwareAgent HardHeaded MICROAgent
python .agents/skills/negolog/scripts/catalog.py --search frequency  # find components
python .agents/skills/negolog-experiment/scripts/summarize.py results/<run> --agent MyAgent
python convert_domains.py Small --platforms genius geniusweb      # domains for other platforms
python -m pytest -q tests                                          # framework tests
```
