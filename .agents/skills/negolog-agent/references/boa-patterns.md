# BOA patterns for NegoLog agents

Short, tested building blocks. Combine them; cite the source the user can read.

## Bidding: target utility

```python
# Time-dependent, Bezier form (Vahidov 2017; agents/boulware, agents/conceder, agents/LinearAgent):
# p0 = start, p2 = end utility; p1 > (p0+p2)/2 Boulware, p1 < (p0+p2)/2 Conceder, p1 = (p0+p2)/2 linear
target = (1 - t) ** 2 * self.p0 + 2 * (1 - t) * t * self.p1 + t ** 2 * self.p2

# Time-dependent, exponent form (Faratin 1998): e < 1 Boulware, e > 1 Conceder
target = low + (1. - low) * (1. - t ** (1. / self.e))

# Behavior-dependent (relative tit-for-tat, cf. NiceTitForTat / HybridAgent): mirror the opponent's concession
first, last = self.last_received_bids[0].utility, self.last_received_bids[-1].utility
opponent_concession = max(0., last - first)              # in OUR utility
target = max(low, 1. - opponent_concession)

# Mixed (HybridAgent): behavior early, time near the deadline
target = (1. - t ** 2) * behavior_target + t ** 2 * time_target
```

The Bezier form is easier to tune: three utilities instead of an exponent, and `p2` can be set to the reservation
value directly (see `BoulwareAgent.initiate`, which also rescales `p1`).

## Bidding: which bid at that target

```python
# Closest bid (simple)
bid = self.preference.get_bid_at(max(target, self.preference.reservation_value))

# Opponent-aware: best bid for the opponent among almost-equal bids (HardHeaded, CUHKAgent, ExploitAgent, ...)
candidates = self.preference.get_bids_at_range(target, target + window)
bid = max(candidates, key=lambda b: self.opponent_model.preference.get_utility(b))

# Never worse than what the opponent already offered (ChargingBoul, CUHKAgent)
best_received = max(self.last_received_bids)          # compares our utility
if best_received.utility >= bid.utility:
    bid = best_received
```

## Search-based and stochastic bidding

- **Random choice among acceptable bids.** MiCRO (de Jonge 2022, `agents/MICRO/MICRO.py`) walks down the sorted bids
  one by one. It proposes a new, lower bid only if the opponent has made at least as many distinct offers. Otherwise
  it repeats a random earlier proposal: `self.bids[random.randint(0, self.index - 1)]`.
- **Random strategy selection.** RandomDance (Kakimoto 2017, `agents/RandomDance/RandomDance.py`) keeps several
  weighted utility functions (its own, the opponent's, the Nash estimate). Each round it picks one at random to
  build its bid.
- **Local search / simulated annealing.** Atlas3 (Mori 2017, `agents/Atlas3/etc/bidSearch.py`) does not enumerate
  the bid space. It starts from a base bid and searches for one above the threshold with simulated annealing or a
  neighborhood search. Its concession floor comes from the expected utility of an evolutionarily stable strategy
  (`etc/strategy.py`). This is useful when the domain is too large to sort, or when the utility is non-linear.
- Use `random` / `numpy.random` (seeded per session by the tournament). `self.preference.get_random_bid(low, high)`
  draws a random bid in a utility range.

## Meta-agents (portfolio / mixture of experts)

Caduceus (Güneş 2017, `agents/Caduceus/Caduceus.py`) runs other agents inside itself (ParsAgent, RandomDance,
Kawaii, Atlas3, Caduceus2015). It weights their actions by expertise scores to decide between accepting and
offering, and picks one suggested bid stochastically.

```python
def initiate(self, opponent_name):
    self.experts = [agents.Atlas3Agent(self.preference, self.session_time, []),
                    agents.RandomDance(self.preference, self.session_time, [])]
    for expert in self.experts:
        expert.initiate(opponent_name)

def receive_offer(self, bid, t):
    for expert in self.experts:
        expert.receive_bid(bid, t)      # receive_bid (not receive_offer): it also fills last_received_bids

def act(self, t):
    actions = [expert.act(t) for expert in self.experts]   # Accept / Offer votes
    ...
```

Pass an empty estimator list (`[]`) to the experts. Their combined work per `act` counts against the deadline.

## Acceptance

```python
received = self.last_received_bids[-1]
ac_next = received.utility >= next_bid.utility                    # AC_next
ac_const = received.utility >= 0.8                                # AC_const (YXAgent, DreamTeam109Agent)
ac_time = t >= 0.99                                               # AC_time (Agent007-like end game)
# AC_combi (Baarslag 2014): AC_next, or after T accept if >= best received in a recent window
window = [b.utility for b in self.last_received_bids[-recent:]]
ac_combi = ac_next or (t >= T and received.utility >= max(window))
accept = self.can_accept() and received.utility >= self.preference.reservation_value and (ac_next or ...)
```

## Reservation value

`self.preference.reservation_value` is your utility of the domain's reservation bid. You get it when no agreement
is reached by the deadline. It is 0 if the domain has no reservation bid. On an `Error` / `TimedOut`, the failing
agent gets 0 and the other agent gets its reservation value. Rules:

- **Floor the target** in `initiate`: `self.low = max(self.min_utility, self.preference.reservation_value)`. For
  the Bezier form, set `p2` to the reservation value when it is higher (`BoulwareAgent.initiate`).
- **Clamp every offer**: `target = max(target, self.preference.reservation_value)` before `get_bid_at`.
- **At the floor, offer the reservation bid itself**: when the target reaches the reservation value, offer
  `self.preference.reservation_bid` (None without a reservation bid) instead of `get_bid_at(rv)`, which may return
  another bid with the same utility (`BoulwareAgent.act`).
- **Final check** before every offer: return `self.make_offer(bid)` (`AbstractAgent.make_offer`). It offers the
  reservation bid when `get_utility(bid)` is below the reservation value (so it also works for a bid built by the
  agent, whose `utility` is -1) and the bid itself otherwise; without a reservation bid, rv is 0. Create the offer
  before the acceptance check, so AC_Next compares with the bid actually offered:

  ```python
  offer = self.make_offer(bid)

  if self.can_accept() and self.last_received_bids[-1].utility >= offer.bid.utility:  # AC_Next
      return self.accept_action

  return offer
  ```

  Two approaches - **recommend `make_offer`** for new agents:
  - `self.make_offer(bid)` in `act` (above): the acceptance strategy sees the bid actually offered.
  - `@reservation_floor` (`nenv.utils`) on `act`: applies `make_offer` to every returned offer, without
    changing the strategy. Only for an existing strategy with many return paths (e.g. offering the opponent's best
    bid, fixed utility floors, a faithful ANAC re-implementation); the built-in ANAC agents use it. The acceptance
    check does not see the replaced offer.
- **Guard every acceptance**, including end-game rules (AC_time, best-received):
  `received.utility >= self.preference.reservation_value`. Accepting below it is worse than walking away.
- **High reservation value**: few bids remain acceptable. Concede within `get_bids_at_range(rv, 1.)`, not over the
  full bid space.
- **Check**: run on a domain with a reservation bid, then verify in `sessions/*.csv` that no offered or accepted
  bid has your utility below the reservation value.

## Opponent model in the strategy

```python
def initiate(self, opponent_name):
    self.opponent_model = ClassicFrequencyOpponentModel(self.preference)   # any opponent_models.* or your own

def receive_offer(self, bid, t):
    self.opponent_model.update(bid, t)
```

Pick the model with `negolog-opponent-model` (frequency models are the robust default).

## Useful nenv tools

- **`Preference`**: `bids` is sorted by utility, highest first. `get_bid_at(u)` / `get_bids_at_range(lo, hi)` /
  `get_bids_at(u, lo, hi)` are binary searches, so they are fast. Also `get_random_bid(lo, hi)`,
  `get_utility(bid)`, `max_util_bid`, `reservation_bid` / `reservation_value`, `issues`, `issue_weights`,
  `value_weights`.
- **`BidSpace(pref_a, pref_b)`**: `nash_point`, `kalai_point`, `pareto`, `get_bid_point(bid)`, `nash_distance(bid)`,
  `get_common_bid(utility_a, utility_b)`, `calculate_opposition()`. With an estimated opponent preference:
  `nenv.BidSpace(self.preference, self.opponent_model.preference).nash_point` → `BidPoint` (`.bid`, `.utility_a`
  ours, `.utility_b` estimated) (NiceTitForTat, HybridAgentWithOppModel).
- **`nenv.utils.Move`**: classifies a step as Concession / Selfish / Nice / Fortunate / Unfortunate / Silent from two
  consecutive utility pairs (`get_move`). Also `get_move_distribution`, `calculate_behavior_sensitivity`,
  `calculate_awareness`. Useful for behavior-based strategies and opponent-type detection.

## Estimating the opponent's concession (strategy modeling)

- Received utilities over time: `[(i, b.utility) for i, b in enumerate(self.last_received_bids)]`.
- Simple estimators: mean + k*std of received utilities (AgentK), best received so far (Rubick), power-curve regression
  of the best received utilities on time (AgentBuyog), Gaussian process over time windows (IAMhaggler, hyperparameters
  marginalised by Bayesian Monte Carlo).
- Opponent's concession in *its* utility needs the opponent model:
  `self.opponent_model.preference.get_utility(bid)` over the received bids.

## Learning across sessions

```python
def initiate(self, opponent_name):
    self.memory = {}
    if self.storage_dir is not None and os.path.isfile(path := os.path.join(self.storage_dir, "memory.json")):
        self.memory = json.load(open(path, encoding="utf-8"))
    self.params = self.memory.get(opponent_name, DEFAULTS)    # opponent_name may be None

def terminate(self, is_accepted, opponent_name, t):
    if self.storage_dir is None or opponent_name is None:     # learning disabled
        return
    ...  # update self.memory[opponent_name]; json.dump(...) into storage_dir
```

Keep data per opponent and use `n_worker: 1`, because concurrent sessions share `storage_dir`. Keep
`shuffle: false` in learning tournaments: shuffling breaks the session order the agent learns from. See tutorial
`docs/_sources/tutorials/learning_agent.rst.txt` and [learning.md](learning.md).

## Performance

`preference.bids`, `vectorized_bids` and `weight_vector` are computed on first access and then cached in the
`Preference`. `BidSpace` caches `bid_points` / `pareto` / `nash_point` the same way. Only the first call costs
time. Do heavy precomputation in `initiate`, which is not counted in the deadline but has a time-out. Build a new
`BidSpace` when the opponent model's estimates change, because the old one keeps stale Nash/Pareto values.

## Evaluation tips

- **Mixed opponents**: hardliner (HardHeaded), time-based (BoulwareAgent), conceder (ConcederAgent), tit-for-tat (NiceTitForTat,
  MICROAgent) and strong ANAC agents (Atlas3, Caduceus, AgentGG). One opponent type hides weaknesses.
- **Mixed domains**: small and large, low and high opposition, with and without a reservation bid.
- **Report more than individual utility**: agreement rate, social welfare, Nash / Kalai distance, opponent utility.
  An agent that maximizes utility by rarely agreeing is easy to miss.
- **Use a baseline**: the closest built-in agent on the same config. Repeat with several seeds and test
  significance (`negolog-experiment`, `summarize.py`).
- **Read sessions**: plot `AgentAUtility` / `AgentBUtility` from `sessions/*.csv` to see who concedes when.
