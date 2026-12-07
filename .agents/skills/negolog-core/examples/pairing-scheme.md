# Example: other agent pairings (pairing schemes)

## Goal

Generate the sessions of a tournament differently from `RoundRobin` (everyone vs. everyone) and `OneVsAll` (the
first agent vs. the others): e.g. a target group vs. an opponent pool, fixed matches, a Swiss / elimination tournament,
sides fixed by role (buyer always AgentA), or only selected pairs.

## Current design

- `nenv/PairingScheme/AbstractPairingScheme.py`: `generate(config) -> List[NegotiationCombination]`, where
  `NegotiationCombination = Tuple[AgentClass, AgentClass, str, str]` = (AgentA, AgentB, domain, repeat suffix);
  `repeat_suffixes(config)` gives the suffixes of the repetitions; `__call__` shuffles the sessions.
- `OneVsAll.py`, `RoundRobin.py` as examples; the config field `pairing_scheme` takes a class name in
  `nenv.PairingScheme` or a full path (`my_pairings.MyScheme`), so **a user scheme needs no core change**.

## Changes

| Case | Change |
| --- | --- |
| Static pairings (groups, fixed matches, roles) | Only a new subclass of `AbstractPairingScheme`; extra parameters (e.g. group membership) need new optional `TournamentConfig` fields - this is the core part. |
| Adaptive pairings (Swiss, elimination: the next round depends on results) | Core: today all sessions are generated before the tournament starts (and run in parallel). Needs a staged schedule in `Tournament` (generate -> run a stage -> generate the next) and a defined behaviour for `--continue` / `--replay`. |
| Multilateral (3+ agents per session) | `NegotiationCombination` with a list of agents - see [multilateral.md](multilateral.md). |

## Loggers and results

- Summary loggers (`TournamentSummaryLogger`, statistics) assume that every agent meets comparable opponents;
  with groups or adaptive pairings, report per group / stage and check that `StatisticalTestLogger` compares agents
  only on common opponents (it already does for the significance tests).

## Tests (TDD)

- Expected combinations for a tiny config (2-3 agents, 1 domain, 2 repeats) written by hand: count, sides, suffixes.
- Every agent of a group meets every agent of the other group on both sides (if sides matter).
- Default schemes unchanged (`tests/test_pairing_scheme.py`).

## Ask the user

Static or adaptive? Do sides (AgentA / AgentB) matter? Self-negotiation? How are repetitions and `--continue` handled?
