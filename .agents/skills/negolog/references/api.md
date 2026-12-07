# nenv API cheat sheet

Read the source for details: `nenv/Agent.py`, `nenv/Preference.py`, `nenv/Bid.py`, `nenv/BidSpace.py`,
`nenv/OpponentModel.py`, `nenv/EditablePreference.py`, `nenv/logger/AbstractLogger.py`, `nenv/Session.py`.

## Agent (`nenv.AbstractAgent`)

| Member | Notes |
| --- | --- |
| `name` (property, abstract) | Unique name; used in logs and as `opponent_name` of the other side. |
| `initiate(opponent_name)` (abstract) | Set up everything here (not in `__init__`). `opponent_name` is `None` without learning. Not counted in the deadline, but has a time-out. |
| `receive_offer(bid, t)` (abstract) | Called after the framework appended `bid` to `self.last_received_bids` and updated `self.estimators`. `bid.utility` = own utility. |
| `act(t) -> Action` (abstract) | Return `self.make_offer(bid)` (or `nenv.Offer(bid)`) or `self.accept_action`. Check `self.can_accept()` first (False before any offer is received). |
| `terminate(is_accepted, opponent_name, t)` | End of session; save learned data into `self.storage_dir` here. |
| `self.preference` | Own `Preference`. |
| `self.last_received_bids` | Received bids (oldest first) with own utilities. |
| `self.estimators` | Opponent models from the configuration (evaluation only; may be empty). |
| `self.storage_dir` | `agent_storage/<tournament>/<agent name>/` with `learning: true`, else `None`. Shared by all sessions of the agent. |
| `self.session_time` | Time deadline in seconds (if any). |

## Preference (`nenv.Preference`, linear additive utility)

`u(bid) = sum_i w_i * v_i(bid[i])`, weights sum to 1, values in [0, 1].

| Member | Notes |
| --- | --- |
| `bids` | All bids, utilities assigned, **sorted descending**. Generated lazily; XL domains have ~50k bids. |
| `get_utility(bid)` | Utility of a bid. |
| `get_bid_at(u)` | Closest bid to `u` (binary search). Ignores the reservation value. |
| `get_bids_at_range(lo, hi)` / `get_bids_at(u, lower, upper)` | All bids with utility in a range / window. |
| `get_random_bid(lo, hi)` | Random bid in `[max(lo, rv), hi]`. |
| `issues`, `issue_weights`, `value_weights` | Domain structure (`Issue` objects; `issue.values` list of str). |
| `reservation_bid`, `reservation_value` | Outcome without agreement (`None` / 0 if no reservation bid). |
| `max_util_bid`, `min_util_bid` | Best / worst bid. |
| `vectorized_bids`, `weight_vector`, `columns` | One-hot bid matrix and weights: `vectorized_bids @ weight_vector` gives all utilities (fast). |
| `domain_loader(name) -> (prefA, prefB)` | Load a domain by name (module-level function in `nenv`). |

`EditablePreference` / `EstimatedPreference` (opponent models): `pref[issue]`, `pref[issue, value]` get/set weights,
`normalize()` (issue weights sum to 1, values divided by the max under each issue). `EstimatedPreference(reference)`
starts uniform.

## Bid (`nenv.Bid`)

`Bid({"Issue": "value", ...}, utility)`, `bid[issue]`, iteration over `(issue_name, value)`, `copy()`,
`copy_without_utility()`. `<`, `<=`, `>`, `>=` compare **utilities** (also with floats: `bid >= 0.8`); `==` compares
content (hashable, usable as dict keys).

## Actions

`nenv.Offer(bid)` (use `self.make_offer(bid)`: the reservation bid instead of a bid below the reservation value; or
`@nenv.utils.reservation_floor` on `act` for an existing strategy with many return paths),
`nenv.Accept(bid)` (use `self.accept_action`).

## BidSpace (`nenv.BidSpace(prefA, prefB)`) - analysis, both preferences known

`pareto` (list of `BidPoint`), `nash_point`, `kalai_point`, `nash_distance(bid)`, `kalai_distance(bid)`,
`get_bid_point(bid)`, `calculate_opposition()`, `calculate_balance_score()`, `vectorized_utilities`,
`get_common_bid(utility_a, utility_b)`. `BidPoint`: `bid`, `utility_a`, `utility_b`, `product_score`,
`social_welfare`, `distance(point)`, `dominate(point)`.

Inside an agent, use `BidSpace(self.preference, self.opponent_model.preference)` for the **estimated** Nash/Kalai point
(e.g., NiceTitForTat, AgentBuyog, Caduceus2015 do this).

## Opponent model (`nenv.AbstractOpponentModel`)

`__init__(reference)` (call `super().__init__(reference)`; models may override the constructor), `name` (property),
`update(bid, t)`, `preference -> EstimatedPreference` (`self._pref`), `calculate_error(real_pref)` ->
`(rmse, spearman, kendall, pearson, smape)`.

## Logger (`nenv.logger.AbstractLogger`)

`initiate()`, `before_session_start(session) -> [namespaces]`, `on_offer(agent, offer, time, session) -> LogRow`,
`on_accept(...)` (Accept row of the session log), `on_agreement(...)`, `on_failure(time, session)`, `on_session_end(final_row, session) -> LogRow` (tournament row),
`on_tournament_end(tournament_logs, agent_names, domain_names, estimator_names)`, `dependencies()`, `get_path(name)`,
`save_session_data(session, data)` / `load_session_data(row)`, `load_session_log(row)`.
`LogRow` = `{namespace: {column: value}}`. `session.agentA/agentB`, `session.bidSpace`, `session.round`.

## Tournaments

- CLI: `python run.py <config.yaml> [--field value ...]` (every config field is a flag; `python run.py --help`).
- Python: `load_tournament_config(dict_or_yaml, overrides=...)` (`nenv.utils.TournamentConfig`), `nenv.utils.set_drawing_format(...)`,
  `nenv.Tournament(config).run()`; classes can be passed instead of names.
- Single session: `nenv.SessionManager(AgentA, AgentB, domain, deadline_time, deadline_round, estimators, loggers,
  storage_dir=None).run(path)` returns the final row; agents remain at `session_manager.agentA/B`.
- Replay (`--replay`): re-evaluate opponent models / loggers on finished sessions without running agents.
  Continue (`--continue`): resume an interrupted tournament.
- Logs: `LogTable.load(path, "CSV").to_data_frame("TournamentResults")`; `merge([...])` gives
  `Namespace.Column` columns. Results: `Agreement`, `Failure`, `Error`, `TimedOut`.

## Move analysis (`nenv.utils`)

`get_move(prev_own, own, prev_opp, opp)` -> `Silent / Nice / Concession / Unfortunate / Selfish / Fortunate`
(DANS framework, Hindriks et al. 2011); `calculate_behavior_sensitivity`, `calculate_awareness`,
`calculate_move_correlation`.
