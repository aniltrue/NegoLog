# Example: partial self-preference (preference uncertainty)

## Goal

Agents know their own preferences only partially (as in ANAC 2019-2020), e.g. a ranking of a few bids instead of the
utility function. The **real preference stays in the framework**: the `Session`, the `BidSpace` and the loggers use
it; the agent gets only the partial view.

## Literature

- ANAC 2019 (preference uncertainty): Aydoğan et al. (2020) [repo]; agents `SAGAAgent`, `AgentGG` [repo].
- ANAC 2020 (uncertainty + elicitation with a cost): `AhBuNeAgent`, Yıldırım et al. (2023) [repo].
- Estimating own preferences with linear programming: Tsimpoukis, Baarslag, Kaisers & Paterakis (2018), Automated
  negotiations under user preference uncertainty: a linear programming approach, AT 2018, LNCS 11327,
  doi:10.1007/978-3-030-17294-7_9 [web].

## Core changes

1. **`PartialPreference`** (new class, e.g. a subclass or wrapper of `Preference`):
   - keeps the real `Preference` privately (not reachable through the agent's API in normal use);
   - exposes what the agent may know: a **ranking of k bids** (the ANAC 2019 form), optionally partial weights;
   - offers an estimated utility (`get_utility`) computed by a configurable estimator (e.g. the LP approach, or a
     simple one: `EstimatedPreference` fitted to the ranking), so agents that call `get_utility` keep working;
   - optional **elicitation**: `elicit(bid) -> utility` with a cost that is subtracted from the final utility
     (ANAC 2020).
2. **Agent side**: `SessionManager` gives `agent.preference = PartialPreference(...)` when the setting is on. The
   `Session` keeps evaluating with the real preferences (it already reads `agentX.preference` - change these reads to a
   framework-side reference such as `session.real_preference_a`, so they never use the partial one).
3. **Config**: `preference_uncertainty: bool = False`, `known_ratio: float` (share of bids in the ranking, e.g. 0.1)
   or `known_bids: int`, `elicitation_cost: float = 0.`, the estimator class; seeded selection of the known bids.

## Agents

- Natively designed: `SAGAAgent` (estimates its preferences with a genetic algorithm - enable the commented lines in
  `initiate` and remove `self.pref = self.preference`; do it in a sub-class with a new `name`), `AgentGG`
  (ANAC 2019), `AhBuNeAgent` (ANAC 2020, with elicitation).
- Every other agent works unchanged through the estimated `get_utility` of `PartialPreference` - a quick baseline;
  report it as "with estimated preferences", not as the original agent.

## Opponent models and loggers

- Opponent models are unaffected (they estimate the opponent from its offers).
- Loggers must use the **real** utilities for the results, and may add new metrics: accuracy of the agent's own
  estimate (RMSE / Spearman between estimated and real own utilities, as for opponent models), elicitation count and
  cost, the utility loss caused by uncertainty (same pairing with and without uncertainty).

## Tests (TDD)

- With the setting off: identical results to today.
- The agent never sees real utilities except the known ranking (e.g. the known bids' order matches the real order;
  unknown bids are not returned by any public attribute).
- The final utilities in the tournament log are the real ones; the elicitation cost is subtracted exactly.

## Ask the user

The form of the partial information (ranking of bids? weights? both), the default ratio, which estimator is the
default, elicitation on or off.
