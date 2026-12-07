---
name: negolog-agent
description: Design, implement, improve or debug a negotiating agent (bidding strategy, acceptance strategy, use of an opponent model) in NegoLog by subclassing nenv.AbstractAgent, including learning agents (knowledge base of past sessions as in KBAgent, reinforcement learning, repeated negotiation with storage_dir, LLM-based agents). Use when the user wants a new agent, wants to change how an agent offers or accepts, asks why their agent loses/fails/times out, wants to re-implement a published (e.g. ANAC) agent, or mentions a knowledge base, RL, training a policy, rewards, adapting to an opponent over sessions or an LLM inside an agent.
---

# Negotiating agent development

Load the `negolog` skill first (mental model, API, `catalog.py`, literature). Answer briefly; the user reads code.

## Workflow

1. **Pin down the goal** (ask only what is missing, give your default):
   objective (individual utility / social welfare / agreement rate / human-likeness), deadline type and length,
   domain sizes, opponent population, learning across sessions or not, faithful re-implementation or new design.
2. **Find prior art before designing.** Search the built-ins and the literature for the same problem:
   `python .agents/skills/negolog/scripts/catalog.py --search "<keyword>"`, `negolog/references/strategies.md`,
   `negolog/references/literature.md`. Read the 1-2 closest agents' `act`/`receive_offer`.
3. **Propose a BOA design** in a few lines: Bidding (target utility function + bid selection), Acceptance (condition),
   Opponent model (which, and how it is used), parameters with their source. Name the closest existing agents/papers.
   If the user only asked for advice, stop here. If they asked for an implementation, continue.
4. **Implement** in the user's own module (e.g. `my_agents/my_agent.py`, used as `my_agents.my_agent.MyAgent`),
   starting from [assets/agent_template.py](assets/agent_template.py) or from the closest built-in agent. Patterns:
   [references/boa-patterns.md](references/boa-patterns.md).
5. **Smoke test** (must pass before you say it works):
   `python .agents/skills/negolog/scripts/quick_run.py --agents my_agents.my_agent.MyAgent BoulwareAgent ConcederAgent HardHeaded MICROAgent NiceTitForTat --pairing OneVsAll`
   - zero `Error`/`TimedOut` rows; agreement rate and utility plausible; also run once with `--learning --repeat 3`
     if it learns, and once on a large domain (e.g. `--domains NoNoise_L_OppMed_BalZero_1`) if it searches bids.
   - pytest tests: [references/testing.md](references/testing.md) and
     [assets/test_agent_template.py](assets/test_agent_template.py) (ask / remember per `AGENTS.md`).
6. **Evaluate** properly with the `negolog-experiment` skill (opponent suite, domains, statistics).

## Learning agents (knowledge base, RL, repeated negotiation, LLM)

[references/learning.md](references/learning.md): knowledge base agents (KBAgent), RL tips, rules against leakage, LLM-based agents. Tested RL
pipeline (agent + experience logger + train/eval loop, OneVsAll): [examples/rlboa/](examples/rlboa/). Learning
across sessions: [references/boa-patterns.md](references/boa-patterns.md), "Learning across sessions".
Opponent models learned or tuned on data (priors, time-series forecasting) are built with `negolog-opponent-model`;
the agent only uses them.

## Hard rules

- Subclass `nenv.AbstractAgent`; implement `name`, `initiate`, `receive_offer`, `act`; optional `terminate`.
- **No `__init__` override.** The framework constructs the agent with fixed arguments (`preference`,
  `session_time`, `estimators`) and sets `storage_dir` afterwards. Initialize all state in `initiate`, which runs
  once per session before the first turn and is the only place where `opponent_name` is known. Parameters are
  annotated class attributes with `#:` comments (defaults), and are set or overridden in `initiate`.
- `name` must be unique among the agents of a tournament (it is the log key and the `opponent_name` of the other side).
- **Never accept in the first turn.** Accepting before any offer was received is a forbidden action: the session
  ends with `Error` and your agent gets 0. Always guard with `if self.can_accept() and ...`, and return
  `self.accept_action`, which accepts the last received bid.
- **`act` must return an `Action`**: `self.make_offer(bid)` (or `nenv.Offer(bid)`) or `self.accept_action`, never
  `None` (also an `Error`).
- **Offers must be complete bids.** Every issue must have exactly one valid value; partial bids are not part of
  the protocol. The framework does not validate this, so a partial or invalid bid gives wrong utilities or errors.
  Take bids from `self.preference.bids`, `get_bid_at` / `get_bids_at_range` / `get_random_bid`, or received bids.
  If you build or modify one (crossover, local search), fill every issue from `self.preference.issues` and
  `.copy()` it first, because bids from `preference.bids` are shared.
- **`receive_offer` vs `receive_bid`**: implement `receive_offer(bid, t)` and never override `receive_bid`. The
  framework calls `receive_bid`. It recomputes the bid's utility with your preference, appends it to
  `self.last_received_bids`, updates the configured `self.estimators`, and then calls your `receive_offer`. So
  `last_received_bids` is already updated inside `receive_offer`, and `bid.utility` is your own utility. Call
  `receive_bid` yourself only to forward offers to sub-agents (meta-agents, see boa-patterns).
- Never offer below the reservation value; never accept an offer worth less than it (the disagreement outcome).
  At the floor, offer `self.preference.reservation_bid` itself, not `get_bid_at(rv)`; final check before offering:
  return `self.make_offer(bid)` (recommended), which offers the reservation bid instead of a bid below the reservation
  value. With AC_Next, compare the received bid with `offer.bid`, the bid actually offered. For an existing strategy
  with many return paths (faithful re-implementations), decorate `act` with `nenv.utils.reservation_floor`
  instead (boa-patterns).
- Must work with `opponent_name=None` and `storage_dir=None` (learning disabled).
- Use your own opponent model in the strategy; `self.estimators` are configuration-dependent evaluators.
- Keep `act` fast: no per-turn Python loop over all bids of an XL domain (~50k). `preference.bids` / `BidSpace` are
  cached after the first call and `get_bid_at` / `get_bids_at_range` are binary searches; heavy precomputation goes
  in `initiate`.
- Randomness: use `random` / `numpy.random` (the tournament seeds them per session). A private generator takes its
  seed from them - `random.Random(random.getrandbits(64))` or `np.random.default_rng(random.getrandbits(64))`, as in
  the built-in agents; a constant seed (`random.Random(42)`) is reproducible too, but identical in every session.
  Never `random.Random()` / `np.random.default_rng()` without a seed. ML models fitted from scratch or updated during
  the tournament need the same:
  [references/learning.md](references/learning.md#seeds-and-reproducibility) (scikit-learn, PyTorch, TensorFlow /
  Keras).
- Docstring first paragraph = Web UI tooltip (`**Name**:` + description + citation).
- Re-implementing a paper: paper first, then the authors' code; do not "improve" it; report deviations.
- Preference uncertainty: NegoLog gives every agent its real preferences. `SAGAAgent` (ANAC 2019) estimates its own
  preferences with a Genetic Algorithm only if the commented lines in its `initiate` are enabled (and
  `self.pref = self.preference` removed) - do it in a sub-class with a new `name`. `AgentGG` / `AhBuNeAgent` were also
  designed for uncertainty. Agent table: `negolog-experiment/references/opponent-suites.md`.

## Debugging checklist

| Symptom | Look at |
| --- | --- |
| `Error` result | Console traceback; `sessions/<A>_<B>_Domain<x>.csv` last rows; accept in round 0 (missing `can_accept()`), `None` action, partial/invalid bid, index on empty `last_received_bids`, overridden `__init__`. |
| `TimedOut` | Work per `act` (bid loops, model updates); time-out of `initiate`/`terminate`; `deadline_time` with busy workers (`n_worker`). |
| Never agrees | Target never reaches what the opponent offers; acceptance compares the wrong utility (the received bid's `.utility` is yours); min utility too high for high-opposition domains. |
| Low utility | Concedes too early (e < 1 for Boulware); accepts first acceptable offer instead of AC_next; no end-game logic. |
| Far from Nash/Pareto | Offer opponent-best bid among iso-utility bids (needs an opponent model). |
| Exploited by hardliners | Tit-for-tat element (MiCRO / NiceTitForTat), or lower bound from the opponent's best offer (Rubick). |

Session logs: `results/<run>/sessions/*.csv` - columns `Round, Time, Who, Action, AgentAUtility, AgentBUtility,
BidContent`. Plot the two utility curves to see who concedes when.
