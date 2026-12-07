# RLBOA-style Q-learning agent (tested pipeline example)

A minimal reinforcement learning (RL) loop in NegoLog, in the spirit of RLBOA (Bakker et al. 2019):

| File | Role |
| --- | --- |
| `q_agent.py` | Tabular Q-learning agent. State = time bucket x best-received-utility bucket, action = target utility level, bid = closest bid to the target, acceptance = AC_next. Reads the Q-table and the exploration rate from environment variables. |
| `experience_logger.py` | Collects the `(state, action)` trajectory of the agent and the terminal reward (own final utility) per session, works with parallel sessions (`save_session_data`), and fits the Q-table with every-visit Monte Carlo in `on_tournament_end`. |
| `train.py` | Alternates training tournaments (exploration, training domains) and evaluation tournaments (greedy, held-out domains) and prints the test utility per iteration. |

```
python .agents/skills/negolog-agent/examples/rlboa/train.py --iterations 5 --run-dir results/rlboa_demo
```

## Use OneVsAll for training and evaluation

Run the training and evaluation tournaments with `pairing_scheme: OneVsAll` and the learner as the **first** agent.
The learner then negotiates with every opponent on both sides (AgentA and AgentB), and the opponents do not
negotiate with each other. With RoundRobin, most sessions are opponent-vs-opponent: they give no experience, cost
time, and mix other agents into the evaluation numbers.

## It is a skeleton, not a strong agent

The terminal-reward Monte Carlo fit on a tiny table is noisy. Keep the loop and replace the parts:

- **Policy**: a PyTorch / Stable-Baselines3 model loaded in `initiate` (class-level cache), instead of the Q-table.
- **State features**: only what the agent may know (`references/learning.md`, "RL tips").
- **Fitting step**: in the logger's `on_tournament_end` for small models, or in a separate script between the
  tournaments for deep RL.

## Literature to start from (designs that fit this loop)

| Work | What is learned | How it maps here |
| --- | --- | --- |
| Bakker, Hammond, Bloembergen & Baarslag (2019), RLBOA: A modular reinforcement learning framework for autonomous negotiating agents, AAMAS 2019, 260-268 | Target utility (bidding) with tabular Q-learning on a compressed state | This example |
| Razeghi, Yavuz & Aydoğan (2020), Deep reinforcement learning for acceptance strategy in bilateral negotiations, *Turkish J. EE & CS* 28(4), doi:10.3906/elk-1907-215 | Acceptance only (accept / reject), bidding fixed | Action = accept or not; keep a fixed bidding strategy |
| Arslan & Aydoğan (2022), Actor-critic reinforcement learning for bidding in bilateral negotiation, *Turkish J. EE & CS* 30(5):1695-1714, doi:10.55730/1300-0632.3899 | Continuous target utility with Soft Actor-Critic (SAC); state from the previous offer exchanges and the remaining time; self-play, behavior cloning for a faster start, terminal reward that includes the opponent's utility | Continuous action instead of `ACTIONS`; deep policy trained between tournaments |
| Bagga et al. (2020), A deep reinforcement learning approach to concurrent bilateral negotiation (ANEGMA), IJCAI 2020 (arXiv 2001.11785) | Deep RL bidding policy, supervised pre-training on synthetic data | Pre-train from a dataset (`negolog-logger` dataset template), then fine-tune with this loop |
| Bagga et al. (2022), deep RL over interpretable strategy templates (arXiv 2201.02455) | Parameters / choice of interpretable tactics (time- and behavior-dependent templates) | Action = template parameters (e.g. Boulware `e`, BOA components) |
| Sengupta, Mohammad & Nakadai (2021), An autonomous negotiating agent framework with reinforcement learning based strategies and adaptive strategy switching mechanism, AAMAS 2021 (arXiv 2102.03588) | A set of RL strategies plus an opponent classifier that switches between them | Train one policy per opponent type, classify the opponent online, switch |
| Renting et al. (2024), Towards general negotiation strategies with end-to-end RL, RLC 2024 (arXiv 2406.15096) | Bids directly with a graph neural network over the domain; generalizes to unseen domains | Domain-independent state encoding |

None of these is implemented in NegoLog except this RLBOA-style skeleton. Re-implementing one: paper first, then
the authors' code (`negolog-agent` hard rules).
