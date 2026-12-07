# Example: partial offers (offers on a subset of issues)

## Goal

An offer may fix only some issues (e.g. "salary 60k" without the other issues), as in chat-based and human-agent
negotiation. Agreement still requires a **complete** bid.

## Literature

- Rosenfeld, Zuckerman, Segal-Halevi, Drein & Kraus (2014), NegoChat: a chat-based negotiation agent, AAMAS 2014,
  pp. 525-532 [web] - builds agreements incrementally (partial agreements, issue order from Aspiration Adaptation
  Theory); extended as NegoChat-A, *JAAMAS* 2016, doi:10.1007/s10458-015-9281-9 [web].
- IAGO allows offers that do not involve all items [web] (see [text-exchange.md](text-exchange.md)).

## Core changes

1. **Bid**: a partial bid = a bid whose content misses some issues (or marks them `None`); `is_complete`.
2. **Preference - utility range**: for a partial bid, the reachable utility interval
   `[min, max]`: the fixed issues contribute their weighted values; each missing issue contributes the minimum / maximum
   weighted value of that issue. A complete bid has `min == max == get_utility(bid)`. Also `get_expected_utility`
   (e.g. mean value of missing issues) for agents that need one number.
3. **Session**: partial offers are logged with the range (`AgentAUtilityMin/Max`, ...); **acceptance only of a
   complete bid** - the agent's `can_accept()` and the `Session` both check that the last received offer is complete
   (accepting a partial one is the forbidden action). Optional: accumulated partial agreements (NegoChat-style) where
   agreed issues are fixed for the rest of the session.
4. **Config**: `partial_offers: bool = False`.

## Agents

- Built-in agents can receive partial bids through a small adapter: complete the bid for them (e.g. fill the missing
  issues with the values best for the receiver, or the expected values) and pass the range / expected utility.
  Their own offers stay complete - the setting is then asymmetric but valid.
- A native partial-offer agent: NegoChat's incremental strategy.

## Opponent models

Frequency models can count only the issues present (skip missing issues in the value counts, and no "unchanged issue"
weight update for missing ones); Bayesian / COMB need the likelihood of a partial bid (marginalize the missing issues).
A model adapter that does this for all frequency-based models is a small change.

## Loggers

Use the range (or the completed bid) consistently: BidSpace distances and moves only for complete bids, or with
an explicit convention (e.g. the midpoint) documented in the log columns.

## Tests (TDD)

- Utility range of a hand-made partial bid on a two-issue domain (literal min / max).
- Range collapses to the utility for a complete bid.
- `can_accept()` False and `Session` error when accepting a partial bid; agreement on a complete bid.
- Frequency model ignores missing issues (hand-derived counts).

## Ask the user

Missing issues as absent keys or `None`? Range only or also expected utility? Accumulated partial agreements or not?
