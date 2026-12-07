# AI guidance for NegoLog

This folder helps AI coding assistants (Claude Code, Codex, Cursor, Copilot, Gemini, ...) work well in NegoLog:
develop agents, opponent models and loggers, run experiments, and build learning (RL / data-driven / LLM-based)
agents - grounded in the built-in components and the negotiation literature.

| Path | What it is |
| --- | --- |
| `../AGENTS.md` | Entry point read by most assistants (behavior rules, repository map, commands). `../CLAUDE.md` imports it. |
| `skills/` | Task playbooks (the only copy; `../.claude/skills` is a symlink to it) in the [Agent Skills](https://agentskills.io) format (`SKILL.md` + `references/`, `scripts/`, `assets/`, `examples/`). |
| `graph/` | NegoLog knowledge graph: code graph (graphify, AST) + knowledge layer (techniques, papers, model usage). |

## Skills

| Skill | Purpose | Tools inside |
| --- | --- | --- |
| `negolog` | Core: mental model, API cheat sheet, technique -> component map, literature map (game theory, BOA, ANAC, opponent modeling, time series, RL, LLM, human-agent), research protocol, domains | `scripts/catalog.py`, `scripts/quick_run.py` |
| `negolog-agent` | Agent design -> implementation -> smoke test -> tests -> debugging; learning agents (knowledge base, RL, repeated negotiation, LLM) | `assets/agent_template.py`, `assets/test_agent_template.py`, `references/boa-patterns.md`, `references/learning.md`, `references/testing.md`, `examples/rlboa/` (RL agent + experience logger + OneVsAll train/eval loop) |
| `negolog-opponent-model` | Choosing, implementing, testing, fairly evaluating (replay) and tuning on collected data opponent models; priors, behavior models (time-series forecasting) | `assets/opponent_model_template.py`, `assets/test_opponent_model_template.py`, `references/models.md`, `references/behavior-models.md`, `references/metrics.md`, `references/testing.md` |
| `negolog-logger` | Metrics, logs, data collection (session logs for large data, small dataset example), parallel- and replay-safe loggers, built-in logger catalog, nenv helpers, file / graph formats, pandas / scipy / scikit-learn, tests | `assets/metric_logger_template.py`, `assets/dataset_logger_template.py`, `assets/test_logger_template.py`, `references/builtin_loggers.md`, `references/nenv_usage.md`, `references/data_and_formats.md`, `references/testing.md` |
| `negolog-experiment` | Experiment types (incl. ablation, data-driven), opponent suites, domain selection, configs, metrics, statistics, analysis | `scripts/summarize.py`, `scripts/compare.py`, `references/experiment-types.md`, `references/opponent-suites.md`, `references/metrics.md` |
| `negolog-graph` | Querying the knowledge graph, keeping it up to date | `../graph/build_graph.py` |
| `negolog-core` | New features and changes in the NegoLog core (`nenv/`): style, TDD, test map, graph, CHANGELOG, example extensions | `references/style.md`, `references/testing.md`, `examples/` (9 design guides) |

Design choices (adapted from common skill practice, e.g. Anthropic's skill guidelines and obra/superpowers'
"verification before completion" and "brainstorm before building"): short `SKILL.md` files with details in
references (progressive disclosure), concrete commands that were tested, a "verify before claiming done" step in every
workflow, and explicit confidence markers in the literature map.

## Using it

- **Codex**: reads `AGENTS.md` and `.agents/skills/`.
- **Claude Code** (and Copilot): reads `.claude/skills` (the symlink); `CLAUDE.md` loads `AGENTS.md`. On Windows without
  symlink support git checks the symlink out as a small text file; enable Developer Mode and run
  `git config core.symlinks true` and `git checkout -- .claude/skills`, or the assistant finds the skills via `AGENTS.md`.
- **Other tools**: point them to `AGENTS.md`; it tells the assistant to read the matching `SKILL.md`.

## Maintaining it

```bash
pip install graphifyy                            # once, for the code graph
python .agents/graph/build_graph.py              # rebuild the graph after code changes
python .agents/graph/build_graph.py --skip-code --extra my_agents   # knowledge layer only, incl. your modules
```

When adding a built-in component, also add it to `TECHNIQUES` in `graph/build_graph.py` and to
`skills/negolog/references/strategies.md`; its docstring references are picked up automatically.
