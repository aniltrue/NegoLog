# Example: multilateral negotiation (3+ agents)

## Goal

Sessions with N agents under the Stacked Alternating Offers Protocol (SAOP): agents take turns; each one accepts
the current offer or makes a new one; an agreement needs the acceptance of all other agents.

## Literature

- Aydoğan, Festen, Hindriks & Jonker (2017), Alternating offers protocols for multilateral negotiation, in *Modern
  Approaches to Agent-based Complex Automated Negotiation*, Springer, doi:10.1007/978-3-319-51563-2_10 - SAOP (used
  in ANAC 2015) and AMOP [web]; NegoLog's bilateral `Session` follows SAOP [repo: literature.md].
- ANAC 2015 (Fujita et al. 2017), 2016, 2017-2018 repeated multilateral (Aydoğan et al. 2021) [repo].
- Meta-agent for multilateral negotiation: Güneş, Arditi & Aydoğan (2017) [repo].

## Core changes

1. **Session**: `agents: List[AbstractAgent]` instead of `agentA` / `agentB`; turn order, the current offer, the
   set of agents that accepted it; agreement when all others accepted. Agents receive the offers of every agent
   (`receive_bid(bid, t)` plus the sender - e.g. a new optional `sender` argument or a `receive_offer_from` hook).
2. **Pairing**: combinations of N agents (`Tuple[List[AgentClass], str, str]`), e.g. all 3-subsets with
   rotated turn orders; a new `NegotiationCombination` type, keep the bilateral one for N = 2.
3. **BidSpace**: N-dimensional (Pareto frontier, Nash = product of N utilities, Kalai, social welfare).
4. **Logs**: per-agent columns `Agent1Utility ... AgentNUtility` (or a long format with one row per agent);
   session logs with `Who` = agent index.
5. **Compatibility**: N = 2 must give the same logs as today (keep `agentA` / `agentB` as aliases).

## Agents

- Designed for multilateral negotiation (ANAC 2015-2017): `Atlas3`, `ParsAgent`, `RandomDance`, `Kawaii` (2015),
  `Caduceus`, `YXAgent`, `ParsCat` (2016), `PonPokoAgent`, `AgentKN` (2017), and `Caduceus2015`. Their NegoLog ports
  are bilateral: check each port for removed per-opponent logic and restore it from the original code (e.g.
  `RandomDance` weighted-sums the estimated utility functions of several opponents in the original - see its
  docstring - while the port models one opponent).
- Bilateral agents: a general adapter that treats the "opponent" as the last offer of any agent (or as the worst
  case over all agents) - a baseline, report it as adapted.

## Opponent models and loggers

- One opponent model per other agent (`estimators` as a dict by sender).
- **All loggers assume two agents** (`AgentA` / `AgentB` columns, `BidSpace` metrics, moves, statistics): decide per
  logger whether it is generalized, made bilateral-only (skipped with a warning for N > 2) or replaced.

## Tests (TDD)

- N = 2: identical logs and results to the current `Session`.
- N = 3 on a tiny domain with scripted agents: agreement only after all others accept; correct turn order; final
  utilities of all three.
- Error / time-out of one agent: utilities of all agents as defined.

## Ask the user

Protocol (SAOP or AMOP), N fixed or variable, how loggers should report N > 2, which ANAC agents to restore first.
