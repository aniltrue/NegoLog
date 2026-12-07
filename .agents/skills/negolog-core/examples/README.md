# Example extensions of the NegoLog core

Mini design guides for extending NegoLog towards other negotiation settings - general ideas and settings of the ANAC
leagues. They are **proposals, not existing features**: each lists what to change, which built-in components can be
adapted, the literature, and the decisions to ask the user before implementing. Implement them with the workflow of
`../SKILL.md` (design agreement, TDD, style, whole suite, graph, CHANGELOG).

| Example | Setting | Main touch points |
| --- | --- | --- |
| [pairing-scheme.md](pairing-scheme.md) | Other agent pairings (pools, groups, Swiss, ...) | `PairingScheme/`, `TournamentConfig` |
| [partial-preference.md](partial-preference.md) | Preference uncertainty (partial self-preference, elicitation) | `Preference`, `Session`, config, loggers |
| [multilateral.md](multilateral.md) | More than two agents (SAOP) | `Session`, `SessionManager`, pairing, all loggers |
| [text-exchange.md](text-exchange.md) | Messages / arguments, offers optional | `Action`, `Session`, loggers, opponent models |
| [partial-offers.md](partial-offers.md) | Offers on a subset of issues | `Bid`, `Preference` (utility range), `Session` |
| [emotion.md](emotion.md) | Emotion / satisfaction signals | `Action`, `Session` logs, new loggers |
| [repeated-negotiation.md](repeated-negotiation.md) | Multi-session negotiation with shared history | learning mechanism, `SessionManager`, `Tournament` |
| [discounted.md](discounted.md) | Discount factor | `Preference`, `Session`, loggers, discount-aware agents |
| [multi-bid.md](multi-bid.md) | Several bids in one offer (MESO / AMOP-like) | `Action`, `Session`, agents' adaptation |

## Common rules for every extension

- **Backward compatible by default**: the new setting is switched on in the tournament config; with it off, every
  built-in agent, model and logger behaves and logs exactly as before (the existing test suite must stay green and the
  results unchanged).
- **The truth stays with the framework**: when agents see less (uncertain preferences, partial offers, text), the
  `Session` and the loggers still evaluate with the real preferences and complete outcomes.
- **Adapters before rewrites**: let existing agents work in the new setting through a small, general adapter (a base
  class or wrapper) and mark which agents are *natively* designed for it.
- **Logs**: new information goes into new columns / namespaces; existing columns keep their meaning.
- **Tests**: one failing test per new behaviour (TDD), plus a test that the default (setting off) is unchanged.

## Literature labels

`[repo]` cited in NegoLog's docstrings or `negolog/references/literature.md`; `[web]` checked online when this guide
was written (2026-12); `[authors]` confirmed by the NegoLog authors; `[verify]` not checked - verify before citing.

## Further ideas (not detailed yet)

- **Concurrent one-to-many negotiation** (one agent with several parallel bilateral sessions, e.g. a buyer with many
  sellers): Bagga et al. (2020) ANEGMA, IJCAI [repo: literature.md].
- **Preference elicitation with a cost** (ANAC 2020): an extension of [partial-preference.md](partial-preference.md);
  AhBuNe Agent (Yıldırım et al. 2023) [repo].
- **Non-linear / interdependent utilities** (constraint-based domains of ANAC 2014) [verify].
