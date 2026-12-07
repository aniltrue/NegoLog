# Example: multiple bids in one offer (multi-bid)

## Goal

An offer contains several bids (one, two, three or more); the receiver accepts **one of them** or makes a
counter-offer. The `Session` knows which bid was accepted.

## Literature

- Multiple Equivalent Simultaneous Offers (MESOs): Medvec & Galinsky (2005), Putting more on the table, *Negotiation*
  newsletter; Leonardelli, Gu, McRuer, Medvec & Galinsky (2019), MESOs reduce the negotiator dilemma, *Organizational
  Behavior and Human Decision Processes* 152, pp. 64-82 [web] - stronger anchors, perceived as more sincere.
- AMOP (Alternating Multiple Offers Protocol): Aydoğan, Festen, Hindriks & Jonker (2017) [web] - a multilateral
  protocol with multiple offers per round; a related idea with its own rules (read the chapter before reusing them).

## Core changes

1. **Action**: `Offer(bids: List[Bid])` (keep `Offer(bid)` working: `bid` is the first / only bid);
   `Accept(bid)` names which offered bid is accepted - the `Session` checks that it is one of the last offered bids.
2. **Session**: validates the number of bids against the config (**lower bound and / or upper bound - ask the user**,
   e.g. "at least two" or "at most three"); a wrong count is an `Error` of that agent. Logs all offered bids of a
   turn (e.g. one row per bid with a `BidIndex`, or a list column) and the accepted one.
3. **Config**: `multi_bid: bool = False`, `min_bids: int = 1`, `max_bids: Optional[int] = None`.

## Agents (quick adaptation)

- **Receiving**: a small adapter in the base flow - for a multi-bid offer, `receive_bid` gives the agent the best bid
  for itself ("take the one that is best for me"), and `accept_action` accepts that bid. Existing agents need no
  change.
- **Offering when at least k bids are required**: the adapter completes the agent's single bid with the k - 1 other
  bids **closest in own utility** (e.g. from `preference.get_bids_at_range` around the bid's utility, excluding the
  bid itself) - the agent is indifferent among them, so it does not lose utility, and the opponent gets a choice.
- Native multi-bid strategies (MESO-like: iso-utility bids that differ for the opponent) can use an opponent model to
  pick bids that are diverse for the opponent.

## Opponent models

An offer of several bids carries more information (all are acceptable to the sender at similar utility): models can
update on each bid (frequency counts with weight 1/k) - decide and document.

## Loggers

Agreement-based loggers work on the accepted bid. Per-turn analyses (moves, distances, estimator metrics) need a
convention: the best bid for the receiver, the first bid, or all bids - and specialized loggers to track the
intermediate steps (e.g. how diverse the offered bids are for the opponent).

## Tests (TDD)

- Default: single-bid offers, identical logs.
- Accepting a bid that was not offered -> `Error`; accepting the second of two offered bids -> agreement on it.
- Count limits: below `min_bids` / above `max_bids` -> `Error` of the offering agent.
- Adapter: a single bid is completed with the closest-utility bids (literal bids on a tiny domain); the receiving
  adapter picks the best bid for the receiver.

## Ask the user

Lower and / or upper bound on the number of bids? Is the bid count fixed per tournament? How do loggers treat a turn
with several bids?
