---
name: negolog
description: Core knowledge for working in the NegoLog automated-negotiation framework (nenv). Use for any question or task about NegoLog - the negotiation protocol, the nenv API (AbstractAgent, Preference, Bid, BidSpace, opponent models, loggers, tournaments), the built-in agents and opponent models, domains, or the negotiation literature (BOA, ANAC, game theory, opponent modeling, RL/LLM negotiation). Also use it to find which built-in agent or paper already solves a problem before designing something new.
---

# NegoLog core

NegoLog is a Python framework for **bilateral, multi-issue automated negotiation** under the **stacked alternating
offers protocol** with a deadline. `nenv` is the library; `agents/`, `opponent_models/`, `nenv/logger/` hold the
built-in components; `domains/` holds 719 domains. Users extend it with their own modules (e.g. `my_agents/my_agent.py`,
referenced as `my_agents.my_agent.MyAgent`); they do not edit `nenv/` or the built-ins unless they ask to.

## How to work (applies to every NegoLog task)

1. **Answer short.** Lead with the answer or the change. Do not restate the request. Give details, alternatives and
   long explanations only when asked or when a decision depends on them. Reply in the user's language.
2. **Reuse before inventing.** Before proposing a strategy, model or metric, check how the built-ins and the
   literature already solve it, and say so with references (file path + paper):
   - `python .agents/skills/negolog/scripts/catalog.py --search <keyword>` (built-ins **and** the user's modules via
     `--extra`), `--full <ClassName>` for the whole docstring with citations.
   - [references/strategies.md](references/strategies.md): technique -> built-in agents/models that use it.
   - [references/literature.md](references/literature.md): key findings and papers by topic.
   - The code graph (skill `negolog-graph`) for "where/how is X used" questions.
3. **Ask when it matters.** If the objective is unclear, ask 1-3 focused questions, each with a default you would
   pick (see "Questions worth asking" below). Do not ask what you can find in the code.
4. **Research when the knowledge base is not enough.** Follow [references/research.md](references/research.md).
   Never invent a citation, a result or a parameter value; mark anything unverified as such.
5. **Verify before claiming done.** Run the component (`scripts/quick_run.py`) and report errors, time-outs and the
   numbers you got. If you could not run it, say so.

## Mental model (what an LLM usually gets wrong)

- **Protocol**: AgentA offers first; each turn: `receive_bid` -> `act` returns `nenv.Offer(bid)` (`self.make_offer(bid)`) or `Accept`.
  Accepting in the first round, returning `None`, raising, or exceeding the time limit ends the session as
  `Error`/`TimedOut`. Without agreement both get their **reservation value** (utility of the domain's reservation
  bid, 0 if none).
- **Time** `t` is normalized to [0, 1]: `round / deadline_round` or elapsed/`deadline_time` (the max of both when both
  are set). Round-based deadlines are deterministic; prefer them for experiments.
- **Agents are re-created for every session.** Attributes do not survive between sessions; only files in
  `self.storage_dir` do, and only with `learning: true` (otherwise `storage_dir` and `opponent_name` are `None` and
  the agent must still work).
- **Do not override `__init__`** in an agent; initialize in `initiate(opponent_name)`. Fixed parameters are
  type-annotated class attributes with `#:` comments.
- **Private preferences**: the agent knows only `self.preference`; the opponent's must be estimated (opponent model).
  `self.estimators` are the *configured* models for evaluation - the strategy should create its own model.
- `Preference.bids` is sorted by utility (descending). `get_bid_at(u)` returns the closest bid and ignores the
  reservation value - clamp with `max(u, self.preference.reservation_value)`.
- `Bid` comparisons (`<`, `>=`) compare **utilities**; `bid == other` compares content. A received bid's `.utility`
  is the **receiver's** utility.
- Each session runs in its own process/thread; with `n_worker > 1` sessions run in parallel worker processes
  (state on `self` in loggers is not shared with `on_tournament_end`).
- **Opposition** (competitiveness: distance of the Kalai point to (1, 1)) and **balance score** (signed mean of
  `u_A^(r) - u_B^(r)` over rank-sorted utilities; > 0 favors A) are bid-space properties that ignore reservation
  values; `BalHigh` in a domain name is the absolute value. Formulas and meaning:
  [references/domains.md](references/domains.md#domain-metrics-opposition-and-balance-score-often-misread).
- A tournament **deletes its `result_dir`** before starting (`clean_result_dir: true`). Use a new `result_dir`.
- **Seeds**: with `seed`, the tournament seeds Python `random` and NumPy's global generator before each session (a
  seed per session). Every randomness in user code (agents, opponent models, loggers, ML models) must come from them
  or from a fixed constant seed - never from an unseeded generator (`random.Random()`, `np.random.default_rng()`,
  `torch` / TensorFlow without a seed), which makes a seeded tournament irreproducible. Own generator:
  `random.Random(random.getrandbits(64))`, as the built-in agents do. ML frameworks:
  `negolog-agent/references/learning.md`, "Seeds and reproducibility".

API cheat sheet: [references/api.md](references/api.md). Domains: [references/domains.md](references/domains.md).

## Task routing

| Task | Skill |
| --- | --- |
| Design / implement / debug an agent (bidding, acceptance, strategy), incl. learning agents (knowledge base, RL, repeated negotiation, LLM) | `negolog-agent` |
| Design / implement / tune / evaluate an opponent model; priors, behavior models (time-series forecasting) | `negolog-opponent-model` |
| Write a logger, a metric, collect data (datasets for learning) | `negolog-logger` |
| Plan, run and analyze experiments (opponents, domains, metrics, statistics) | `negolog-experiment` |
| Navigate the code base (where is X, what calls Y) | `negolog-graph` |
| Change NegoLog itself (`nenv/`, framework classes, protocol, built-in loggers) | `negolog-core` (+ `negolog-graph`) |

Data-driven work fits NegoLog well (every offer is logged, loggers export datasets, replay re-evaluates models on the
same sessions, `storage_dir` keeps knowledge between sessions), and there are examples for each approach (experiment
designs: `negolog-experiment/references/experiment-types.md`, "Data-driven experiments"):

| Approach | Example | Skill |
| --- | --- | --- |
| Collecting data (session logs, observable features) | Yesevi et al. 2023 (one estimator + `EstimatedUtilityLogger`) | `negolog-logger` |
| Knowledge base of past sessions | `KBAgent` (`build_kb.py`) | `negolog-agent` |
| Prior knowledge (empirical / fixed-pie priors) | Johnson & Gratch 2021 | `negolog-opponent-model` |
| Time-series forecasting of the opponent | Yesevi et al. 2023; `AgentBuyog`, `IAMhaggler` | `negolog-opponent-model` (behavior models) + `negolog-logger` |
| Tuning an opponent model on collected data | Doğru et al. 2025 (genetic algorithm) | `negolog-opponent-model` |
| Reinforcement learning | `negolog-agent/examples/rlboa` | `negolog-agent` |
| Repeated negotiation | `Rubick`, `LuckyAgent2022`, `ExploitAgent`, ... | `negolog-agent` |

Public documentation: `docs/_sources/**/*.rst.txt` in this repository (plain text of
<https://aniltrue.github.io/NegoLog/>): tutorials `first_agent`, `agent_with_opponent_model`, `learning_agent`,
`opponent_model`, `logger`, `pairing_scheme`, `log_analysis`, `python_api`, `domain_generation`; user guide
`configuration`, `components`, `domains`, `results`. Their Sphinx source (`docs_src/`) is an optional submodule;
see `negolog-core` to download it.

## Questions worth asking (with sensible defaults)

- **Objective**: individual utility (ANAC default) / social welfare or Nash distance / agreement rate / human-likeness?
- **Setting**: round deadline (default 100-500 rounds) or real time; domain sizes (small < 1k bids vs. XL 50k);
  reservation values; learning across sessions?
- **Opponents**: which population matters (baselines, hardliners, ANAC winners, human-like)?
- **Constraints**: must it be faithful to a paper (then follow the paper, then the authors' code - never "improve"
  it silently), or is it a new design?

## Code conventions (for code that may be contributed back)

- First docstring paragraph = Web UI help tip: `**Name**:` then a 1-3 sentence description and a citation like
  `[Author2024]_`, with `.. [Author2024] full reference <https://doi.org/...>` at the end.
- `:param x:` / `:return:` docstrings, float literals as `1.`/`0.`, `typing` (`List`, `Dict`, `Optional`).
- Simple, readable code; no defensive over-engineering. Tests assert behavior, never the full list of components.
