# Example: repeated (multi-session) negotiation with shared history

## Goal

Agents negotiate repeatedly with the same opponent (and domain) and use what happened before - not only what they
saved themselves, but the **history the framework provides**: previous agreements, outcomes and offer histories.

## Literature

- ANAC 2017-2018 repeated multilateral league (Aydoğan et al. 2021) [repo] - agents received data of previous
  sessions.
- Learning across sessions via `storage_dir` in NegoLog: DreamTeam109 (ANAC 2022, Aydoğan et al. 2023), ExploitAgent
  (Renting 2023), AntHeart (ANAC 2023), LuckyAgent2022 (Ebrahimnezhad 2022), ChargingBoul (Shymanski 2025), Rubick
  [repo].
- Knowledge base of past negotiations: Oshrat, Lin & Kraus (2009) - `KBAgent` reads a fixed, bundled `kb.json` (offline
  data, not learned during the tournament) [repo].

## Current design

- `learning: true` in the config: each agent gets `opponent_name` in `initiate` / `terminate` and its own
  `storage_dir` (`agent_storage/<tournament>/<agent>/`) - see `SessionManager` and `TournamentConfig`.
- The agent decides what to save in `terminate(is_accepted, opponent_name, t)`; nothing else is passed.
- Tests: `test_agent_completes_repeated_sessions_with_learning` and the per-agent learning tests in
  `tests/test_agents.py`.

## Core changes

1. **Session history object** given by the framework, e.g. `agent.history: List[SessionRecord]` (or a method
   `previous_sessions(opponent_name)`): for each previous session with this opponent - domain, agreement (bid and own
   utility), result, number of rounds / time, optionally the offer history from the agent's own perspective (own
   utilities only, never the opponent's real utilities).
2. **Ordering**: sessions of a pair must run in a defined order for the history to be meaningful - today sessions
   are shuffled and may run in parallel. Options: run the repetitions of a pair sequentially in one worker, or a
   staged tournament (see [pairing-scheme.md](pairing-scheme.md)).
3. **Storage**: written by the framework next to the agent's own storage (`storage_dir/../history/`), so `--continue`
   restores it.
4. **Config**: `share_history: bool = False`, which fields are shared (agreements only / full offer history).

## Agents

The learning agents above already save their own data in `storage_dir`; with the framework history
they could drop part of that code (keep the original behaviour as default for faithful re-implementations). Any agent
can use the history through a small mixin (e.g. start from the last agreement's utility).

## Loggers

Per-repetition curves (utility, agreement rate, rounds vs. repetition index) - does the agent improve? Group by
(agent, opponent, domain) and order by repetition.

## Tests (TDD)

- Default: identical to today.
- Two sessions of a pair: the second one receives exactly the first one's record (literal agreement and result).
- No leakage: the record contains no utility of the opponent.
- Parallel run gives the same histories as a sequential one.

## Ask the user

What is shared (agreements, full offers)? Same domain only or across domains? Sequential repetitions or staged
tournament?
