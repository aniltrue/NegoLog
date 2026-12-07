# Using nenv in a logger

Use the framework's own helpers instead of re-implementing them: the values then match the built-in loggers and the
Web UI. Full API: `negolog/references/api.md`; source: `nenv/`.

## What a session callback can read (`session`)

| Attribute | Content | Replay-safe |
| --- | --- | --- |
| `session.agentA` / `agentB` `.preference` | true `Preference` of each side | yes |
| `.estimators` | configured opponent models (same order on both sides); `.name`, `.preference` | yes (updated from the log) |
| `.last_received_bids` | bids received from the opponent, utility in own preference | yes |
| `.name` | agent name as in the logs | yes |
| any attribute the agent sets itself (`self.p2`, a trajectory, its own opponent model) | agent state | **no** - the agent does not run |
| `session.bidSpace` | `BidSpace` of the true preferences (Nash, Kalai, Pareto cached lazily) | yes |
| `session.action_history` | `Offer` / `Accept` actions so far, `.bid` | yes |
| `session.round`, `deadline_round`, `deadline_time` | progress and deadline | yes |
| `session.session_log` | `LogTable` of the running session (all namespaces so far) | yes |
| `session.reservation_bid` | outcome without agreement, or `None` | yes |

`agent` in `on_offer` / `on_accept` / `on_agreement` is `'A'` or `'B'`; get the side's preference with
`session.agentA.preference if agent == "A" else session.agentB.preference`. Do not build `BidSpace` objects per offer:
use `session.bidSpace`, or build one in `before_session_start` (as `BidSpaceLogger`).

## Preference (`nenv.Preference`) and Bid

```python
utility = preference.get_utility(offer)          # true utility of a Bid
preference.reservation_value                     # 0. without a reservation bid
preference.bids                                  # all bids, sorted by utility (descending), with utilities
preference.get_bid_at(0.8)                       # closest bid to a utility
preference.get_bids_at_range(0.7, 0.9)           # bids in a utility window
preference.issues, preference.issue_weights, preference.value_weights
preference.vectorize(offer)                      # one-hot vector (features for ML)
preference.vectorized_bids, preference.weight_vector   # all bids as a matrix, utility = matrix @ weights
str(offer)                                       # offer content as in the session log (BidContent)
```

Load a domain outside a session (e.g. in `on_tournament_end`): `prefA, prefB = domain_loader(row["DomainName"])`
from `nenv.Preference`.

## BidSpace (`nenv.BidSpace`) - outcome space of two preferences

```python
point = session.bidSpace.get_bid_point(offer)    # BidPoint: .utility_a, .utility_b, .product_score, .social_welfare
session.bidSpace.nash_distance(offer)            # Euclidean distance to the Nash point (Bid or BidPoint)
session.bidSpace.kalai_distance(offer)
session.bidSpace.nash_point, .kalai_point, .pareto   # BidPoint / List[BidPoint]
session.bidSpace.calculate_opposition(), session.bidSpace.calculate_balance_score()
point.distance(other_point), point.dominate(other_point)    # Pareto check of a single offer
BidPoint(None, rv_a, rv_b)                       # an outcome without a bid (e.g. reservation values on failure)
```

Distance of a failed session: as `BidSpaceLogger.on_failure` - the reservation bid if it exists, otherwise
`BidPoint(None, reservation_value_a, reservation_value_b)`.

## Opponent models (`agent.estimators[i]`)

```python
estimated = session.agentA.estimators[i].preference      # EstimatedPreference of B, as estimated by A
estimated.get_utility(offer)                              # estimated opponent utility (a feature, not a label)
rmse, spearman, kendall, pearson, smape = estimator.calculate_error(session.agentB.preference)
estimated_space = BidSpace(session.agentA.preference, estimated)   # estimated Nash / Pareto of A
```

Log one namespace per estimator (`estimator.name`), with `AgentA...` / `AgentB...` columns, as the estimator loggers
do. `calculate_error` scores all bids - per offer it is expensive (see `EstimatorMetricLogger` vs.
`EstimatorOnlyFinalMetricLogger`). Never give the true opponent preference to an agent; in datasets keep it only as
a label.

## Moves (`nenv.utils.Move`, DANS)

```python
from nenv.utils import get_move, get_move_distribution, calculate_behavior_sensitivity, calculate_awareness, \
    calculate_move_correlation

move = get_move(prev_own, own, prev_opp, opp)    # Silent / Nice / Concession / Unfortunate / Selfish / Fortunate
get_move_distribution(moves)                     # {"Concession": ratio, ...}
calculate_awareness(own_moves, opponent_moves)
```

The previous own offer of the agent is `session.action_history[-3]` (offers alternate). For moves, depend on
`MoveAnalyzeLogger` and read its `Session.Move` column instead of recomputing.

## Graphs (`nenv.utils.tournament_graphs`)

```python
from nenv.utils import draw_line, draw_heatmap

draw_line({"AgentX": [...], "AgentY": [...]}, self.get_path("my_dir/curve"), "Round", "Utility")
draw_heatmap(matrix, labels_x, labels_y, self.get_path("my_dir/heatmap"), "Opponent", "Agent", fmt=".2f")
```

- `save_path` has **no extension**: the configured `drawing_format` adds `.png`, `.svg` or `.html` (plotly). Create
  the directory first.
- Both also write the data as `<save_path>.csv` (`save_to_csv=False` to skip).
- For other plot types, use matplotlib with the project style: `MATPLOTLIB_STYLE`, `SERIES_COLORS`,
  `series_style(i)`, `PNG_DPI`, `SURFACE_COLOR` from `nenv.utils.tournament_graphs` (see
  `UtilityDistributionLogger`), and honour `tournament_graphs.DRAWING_FORMAT`.

## Logs (`nenv.utils.LogTable`)

```python
tournament_logs.to_data_frame("TournamentResults")        # one namespace as a DataFrame
tournament_logs.merge(["TournamentResults", "MyNamespace"])   # columns "TournamentResults.AgentA", ...
"MoveAnalyze" in tournament_logs                         # whether a namespace exists
session_log = self.load_session_log(row)                  # row = a TournamentResults record
offers = session_log.to_data_frame("Session")
offers = offers.loc[offers["Action"].eq("Offer")]         # the last row may be the Accept
```

Rows of different namespaces of the same `LogTable` are aligned (same row order), so
`zip(to_data_frame("TournamentResults").to_dict("records"), to_data_frame("MyNamespace").to_dict("records"))` pairs
them. Use `.reindex(columns=[...])` when a column may be missing (e.g. no offer in a session).

## Code style (as `nenv/logger/`)

- Class docstring: `**Title**:` paragraph first (Web UI tooltip), then details, `**Note**:` for needs and cost,
  references `[Author2013]_` / `.. [Author2013] ...` at the end.
- Parameters and state as type-annotated class attributes with `#:` comments (`n_bins: int = 10  #: ...`); change
  parameters by subclassing. Use `initiate` instead of `__init__`.
- Typing with `List`, `Dict`, `Optional`, the aliases `LogRow`, `LogTable`; float literals `1.` / `0.`.
- Outputs under `self.get_path(<own directory>)`, created with `os.makedirs` in `on_tournament_end`.
- Details: `negolog-core/references/style.md`.
