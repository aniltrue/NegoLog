# Learning agents (knowledge base, RL, repeated negotiation, LLM)

What an **agent** learns: a strategy driven by a knowledge base of past sessions, its policy (RL), its parameters
against the same opponent over repeated sessions, and LLM-based strategy layers. Data collection is in
`negolog-logger`; opponent models learned or tuned on data (priors, time-series forecasting, tuned parameters) are in
`negolog-opponent-model` - an agent only uses them. Experiment designs: `negolog-experiment`,
"Data-driven experiments". Literature:
`negolog/references/literature.md` sections 8 (RL, repeated) and 9 (LLM).

Before proposing an architecture, ask (with defaults): **what is learned** (bidding target, acceptance, strategy
choice), **from what** (interaction in tournaments, the same opponent over repeated sessions), **generalize to
what** (unseen domains, unseen opponents) and the compute budget.

| Approach | What it learns | NegoLog example |
| --- | --- | --- |
| Knowledge base | Bidding and acceptance from statistics of past sessions of others | `KBAgent`, "Knowledge base agents" below |
| Reinforcement learning | A policy (target utility, acceptance, strategy choice) by interaction | [examples/rlboa/](../examples/rlboa/) (RLBOA-style, tested), "RL tips" below |
| Repeated negotiation | What worked against the same opponent in earlier sessions (`learning: true`, `opponent_name`, `storage_dir`) | `Rubick`, `LuckyAgent2022` (bandit), `DreamTeam109Agent`, `ExploitAgent`, `ChargingBoul`; pattern in `boa-patterns.md`, "Learning across sessions" |
| LLM-based | The LLM as a strategist or language layer over a coded BOA agent | "LLM-based agents" below |

## Knowledge base agents (KBAgent)

`KBAgent` (Oshrat, Lin & Kraus 2009) builds its strategy from a knowledge base (KB) of earlier negotiations of
others:

1. Data: a RoundRobin tournament in the target setting (`tournament_configurations/kb_human.yaml`: all `Human`
   domains, `deadline_round: 20`), with the population filtered on purpose (agents with < 25% agreements in 20
   rounds, ParsAgent and the evaluation opponents excluded) - collection details in `negolog-logger`,
   "Data collection".
2. Build: `agents/KBAgent/build_kb.py` reads `results.csv` + `sessions/*.csv` and stores, per domain and role, the
   offers proposed in each period, the acceptable offers and the agreements in `kb.json` (shipped with the agent,
   loaded in `initiate`).
3. Domain independence: offers are stored as their **rank** in the utility function of that role (Eq. 2 of the
   paper), so the KB also works on unseen domains (pooled when the domain is not in the KB).
4. Use: KDE over the ranks gives the probability that the opponent proposes / accepts an offer and its expected
   agreement utility; the offer list and the acceptance thresholds (backward induction) come from these.

The adaptations to NegoLog are listed in the `KBAgent` docstring.

## RL tips

The loop is inverted: NegoLog calls the agent (`initiate` -> `receive_offer` / `act` -> `terminate`), so the agent
cannot call `env.step()`. Options:

- **Policy inside the agent, learning outside** (the example): the agent acts with an exploring policy and stores
  its trajectory; a logger collects the experiences (`save_session_data`, parallel-safe) and fits the policy in
  `on_tournament_end`, or a script fits it between tournaments. Train and evaluate with **`OneVsAll`**.
- **In-process loop** for many small online updates (deep RL): run sessions with `nenv.SessionManager` in a
  Python loop (`n_worker: 1`), keep the model in a class attribute, update it after each `run`.
- **Gymnasium wrapper** only to reuse an RL library's online algorithms: the session runs in a thread, `act` puts
  the observation into a queue and waits for the action. Keep each step within the time-out.

| Design choice | Options (sources: `examples/rlboa/README.md`) |
| --- | --- |
| State | time / rounds left; received utilities (last k, best, mean, slope); estimated opponent utility of own offers (own opponent model); own domain features (bid count, issue count, reservation value). Domain-independent encodings for unseen domains (Renting et al. 2024, GNN) |
| Action | target utility, discrete (RLBOA) or continuous (Arslan & Aydoğan 2022, SAC); accept / reject only (Razeghi et al. 2020); strategy template or its parameters (Bagga et al. 2022); switch among strategies by opponent type (Sengupta et al. 2021); bids directly (Renting et al. 2024) |
| Reward | own final utility (reservation value on failure) at the end; variants: utility - reservation value, adding the opponent's utility (Arslan & Aydoğan 2022), penalties for `Error` / `TimedOut`. Shaping speeds learning but can change the optimum - report the unshaped objective |
| Opponents | a diverse pool (time-based, hardliner, tit-for-tat, random, ANAC winners, learning agents); hold some out; self-play alone overfits; start with small domains and short deadlines |

## Rules for every learning agent

- **No leakage**: the agent may use only its own preference, the received bids, time, and its own model's
  estimates. `session.bidSpace`, `session.agentB.preference` and true opponent utilities are for labels and
  rewards in loggers only.
- **Generalization**: evaluate on held-out domains (e.g. train `_1`, test `_2` / `_3`) and held-out opponents
  against baselines (Boulware, MiCRO, the best built-in), several seeds, `StatisticalTestLogger`. Report learning
  curves on held-out data, not training utility with exploration.
- **Round deadlines** (`deadline_round`) for training and evaluation, so inference time does not change results;
  every agent call has a time-out.
- **Determinism**: set `seed` and derive every seed of the agent from it (below); read exploration rates and model
  paths from environment variables or files, not from mutable class state (worker processes inherit environment
  variables, not changes made in the main process).
- **Works without learning**: with `storage_dir=None`, `opponent_name=None` or a missing model file the agent
  still negotiates with a sensible default.
- `learning: true` with `n_worker > 1` lets sessions of the same agent write `storage_dir` concurrently - use
  `n_worker: 1` or per-opponent files; keep `shuffle: false`.

## Seeds and reproducibility

With `seed`, the tournament calls `random.seed(s)` and `np.random.seed(s)` before each session, with a seed `s` per
session (from the tournament seed and the session name). Everything random in the agent must follow it:

- **When a seed is needed**: a model fitted from scratch (weight initialization, data shuffling, train/validation
  split), continued / online learning during the tournament (`partial_fit`, fine-tuning in `terminate`, RL updates),
  dropout or sampling at decision time, exploration (epsilon-greedy), random search, LLM calls with temperature > 0
  (seed if the API supports it, else record the outputs).
- **When it is not**: a pre-trained model that is only loaded and used deterministically (inference only).
- **How**: draw one seed per session from the seeded generator in `initiate` (agents are re-created for every
  session) and give it to each library. A constant seed (e.g. `42`) is also reproducible, but then every session uses
  the same random numbers.

```python
import random

seed = random.getrandbits(32)             # In initiate: fixed for a seeded tournament, different per session
rng = random.Random(seed)                 # Own Python generator (not random.Random())
np_rng = np.random.default_rng(seed)      # Own NumPy generator (not np.random.default_rng())
```

| Library | Seeding |
| --- | --- |
| scikit-learn | `random_state=seed` in each estimator (e.g. `MLPRegressor(..., random_state=seed)`, `SGDRegressor(random_state=seed)` for `partial_fit`, `train_test_split(..., random_state=seed)`). `random_state=None` falls back to NumPy's global generator, which is seeded too, but the result then depends on every earlier draw - pass it explicitly. |
| PyTorch | `torch.manual_seed(seed)` (CPU and CUDA) before building the model; `torch.Generator().manual_seed(seed)` for a `DataLoader` / sampling; `torch.use_deterministic_algorithms(True)` for deterministic GPU kernels. |
| TensorFlow / Keras | `keras.utils.set_random_seed(seed)` (also reseeds `random` and NumPy, which is fine since `seed` came from them) before building the model; `tf.config.experimental.enable_op_determinism()` for deterministic GPU ops. |

`torch.manual_seed` and `keras.utils.set_random_seed` are process-wide: in an in-process training loop seed once at
the start of the script; in a tournament each session runs in its own process or thread, so seed in `initiate`.
Record the seed and the configuration with the results, and evaluate several tournament seeds.

## LLM-based agents

- Keep utilities, bid search and acceptance thresholds **in code**; use the LLM as a strategist (choose BOA
  parameters or the strategy per phase, interpret the opponent) or for natural language in human-agent settings
  (`negolog-core/examples/text-exchange.md`). NegotiationArena (Bianchi et al. 2024): LLM negotiators are
  exploitable by simple tactics.
- Budget the calls: decide every k rounds or on phase changes, cache by state, temperature 0, round deadline; a
  slow call ends the session as `TimedOut`.
- API keys from environment variables only; never in logs, storage or code.
- Record prompts and responses on an agent attribute and export them with a logger.
