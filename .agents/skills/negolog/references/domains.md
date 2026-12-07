# Domains

`domains/` has 719 domains (`domains/<namespace>/domain<Name>/` with `profileA.json`, `profileB.json`). The
`Description` column of `domains/catalog.xlsx` describes each one (size, opposition, balance, source). Each namespace
has a `README.md` listing its domains. A tournament accepts domain names or namespaces (`--domains NoNoise/Small`).

## Groups

- **Generated (576)**: names encode the properties, e.g. `NoNoise_S_OppLow_BalZero_1_RvA`:
  - noise: `NoNoise_` prefix or noisy (no prefix),
  - size: `S` (100-1500 bids), `M` (2000-10000), `L` (10001-30000), `XL` (> 30000, targeting 40000-50000),
  - opposition: `OppLow` (0.0-0.2) / `OppMed` (0.2-0.4) / `OppHigh` (0.4-0.6) - see "Domain metrics" below,
  - balance score: **absolute** value, `BalZero` (<= 0.001) / `BalLow` (0.03-0.1) / `BalMed` (0.1-0.2) / `BalHigh`
    (>= 0.2) - the name does **not** tell which side is favored; see "Domain metrics" below,
  - sample `_1`, `_2`, `_3`; reservation variants `_RvEq`, `_RvA`, `_RvB` (same profiles, different reservation bid).
  - Namespaces: `Small`, `Medium`, `Large`, `XLarge`, and `NoNoise/Small`, ... .
- **Literature (143)**: `ANAC` (sub-namespace per year, e.g. `ANAC/2012`), `Genius`, `GeniusWeb`, `Human`
  (`Holiday`, `JobInterview`, `CaSiNo`, `Craigslist`, `DealOrNoDeal`, `JobCandidate`, `NEGOTIATOR`).

## Domain metrics: opposition and balance score (often misread)

Source: `nenv/BidSpace.py` (`calculate_opposition`, `calculate_balance_score`, `kalai_point`, `nash_point`). Both are
properties of the **bid space** (the two profiles together), computed from the true preferences, and both **ignore the
reservation values** (`_RvEq/_RvA/_RvB` variants have the same opposition and balance). Notation: `Ω` all bids,
`N = |Ω|`, `u_A, u_B` the utilities in [0, 1]; each profile has a bid with utility 1.

### Opposition - how competitive the domain is

```
opposition = || (1, 1) - (u_A(k*), u_B(k*)) ||_2        (Euclidean distance)
k* = Kalai point = argmin over the Pareto frontier of |u_A - u_B|
     (ties: closest to (1, 1), then higher u_A)
```

- `0`: one bid gives both sides utility 1 (no conflict). About `0.71`: fully opposed, the Kalai point is near
  (0.5, 0.5). Generated domains use 0-0.6.
- Meaning: how far the "fair" Pareto compromise is from both getting everything. Higher opposition -> lower utilities
  at agreement, more failures for hardliners, more value in reaching the Pareto frontier.
- It is symmetric (no side) and is **not** a correlation of the two profiles (not Pearson/cosine of utilities or
  weights) - two profiles with different issue weights can still have low opposition if logrolling is possible.

### Balance score - which side the bid space leans to

```
balance = (1/N) * sum_{r=1..N} ( u_A^(r) - u_B^(r) )
u_X^(r) = the r-th highest utility of agent X over all bids (each agent's utilities sorted on their own)
        = mean_{ω∈Ω} u_A(ω) - mean_{ω∈Ω} u_B(ω)          (sorting does not change the mean)
```

- **Signed**: `> 0` favors AgentA (profile A), `< 0` favors AgentB, `≈ 0` balanced. Domain names hold only
  `|balance|`; read the sign in the namespace `README.md`, `domains/catalog.xlsx` or
  `BidSpace(a, b).calculate_balance_score()`. Example: `S_OppHigh_BalHigh_1` is +0.204 (A), `S_OppHigh_BalHigh_3`
  is -0.204 (B).
- Meaning: compare the two agents' **outcome ladders** rank by rank. After each side has conceded the same number of
  bids from its best bid (its r-th best bid), the favored side still stands at a higher utility; overall, the bids
  of the domain are better for that side. It is about the shape of the whole bid space - not about the fairness of a
  particular outcome, the Pareto frontier, Nash or Kalai.
- Why it matters: strategies that concede by **rank / number of bids** (MiCRO, AntHeartAgent, rank-based
  tit-for-tat) concede equally in bids, so the favored side ends with the higher utility. Strategies that concede by
  **utility** (time-dependent Boulware/Conceder) are affected differently. Illustrative single sessions (self-play,
  500 rounds; AgentA / AgentB utility):

  | Domain (balance) | MiCRO vs. MiCRO | Boulware vs. Boulware |
  | --- | --- | --- |
  | `S_OppHigh_BalHigh_1` (+0.204) | 0.805 / 0.585 | 0.686 / 1.000 |
  | `S_OppHigh_BalHigh_3` (-0.204) | 0.646 / 0.794 | 0.646 / 0.713 |
  | `NoNoise_S_OppHigh_BalZero_1` (-0.001) | 0.616 / 0.700 | 0.566 / 0.600 |

- In experiments: tournaments play each pairing on both sides, so balance averages out in overall means but not in
  per-side or per-domain results. Compare agents on the same sides, report per balance class, and include unbalanced
  domains when evaluating rank-based strategies (MiCRO already does well on the simple ANAC linear domains; de
  Jonge 2022).

### Conflict level and MiCRO balance values (catalog measures, not generator constraints)

Source: `nenv/BidSpace.py` (`calculate_conflict_level`, `calculate_balance_values`, `calculate_balance_similarity`);
columns `ConflictLevel`, `BalanceValueA`, `BalanceValueB`, `BalanceSimilarity` of `domains/catalog.xlsx` (and
`specs.json`) for all 719 domains. The generator cannot target them; filter the catalog to select by them.

- **Conflict level** (NegMAS; Mohammad, Nakadai & Greenwald 2021, PRIMA 2020, doi:10.1007/978-3-030-69322-0_23):
  the share of bid pairs (not equal for both) where one side's utility rises while the other's falls. `1` =
  zero-sum, `0` = identical preferences. It measures conflict over **all** bids (a rank correlation, like Kendall's
  tau), while opposition looks only at the Kalai point; a domain can have many conflicting pairs but a Pareto bid near
  (1, 1). NegoLog counts all pairs (NegMAS samples <= 10000), so it is deterministic.
- **Balance values** `x_β, y_β` (de Jonge 2022, IJCAI, doi:10.24963/ijcai.2022/32, Definition 2): with `x_i`, `y_i`
  the i-th highest utilities of A and B, `b` = the first `i` where some bid has `u_A >= x_i` and `u_B >= y_i`;
  `x_β, y_β` = minimum `u_A`, `u_B` over these bids. It is where two agents that concede one bid at a time (MiCRO)
  meet; MiCRO never agrees below its balance value against a consistent opponent.
- **BalanceSimilarity** `s = max(|x_N - x_β|, |y_N - y_β|)` (N = Nash point). Low `s` (most ANAC 2012/2013 domains:
  `s <= 0.1`) = rank-based concession already lands near Nash, so the domain is **easy for MiCRO-like strategies**.
  To test whether a strategy beats MiCRO, prefer domains with high `s`. `BalanceValueA - BalanceValueB` shows which
  side rank-based self-play favors (compare with the signed balance score).

### Nash and Kalai points in NegoLog (also often assumed wrong)

- `nash_point`: the bid maximizing `u_A * u_B` - the disagreement point is (0, 0), reservation values are ignored
  (ties: closest to (1, 1), then higher `u_A`).
- `kalai_point`: as in Genius, the Pareto bid with the smallest `|u_A - u_B|` (not a line from the disagreement
  point). In small domains it can be quite asymmetric (e.g. (0.80, 0.59) in `S_OppHigh_BalHigh_1`).
- `nash_distance` / `kalai_distance`: Euclidean distance of an outcome to these points (lower is better).

## Choosing domains

| Purpose | Selection |
| --- | --- |
| Smoke test (seconds) | `NoNoise_S_OppLow_BalZero_1`, `NoNoise_S_OppMed_BalZero_1`, `NoNoise_S_OppHigh_BalZero_1` |
| Balanced benchmark | one sample of each combination: `NoNoise_*_1` (48 domains) |
| Effect of one property | vary only it: `OppLow/OppMed/OppHigh`, or `S/M/L/XL`, or `_RvEq/_RvA/_RvB` |
| Comparability with literature | `ANAC` (and per year), `Genius` |
| Human-like setting | `Human` with a short round deadline (~20 rounds) |
| Train/test split (learning) | train on samples `_1`, test on `_2`/`_3`, or hold out whole size/opposition groups |

Notes: MiCRO-style simple strategies do very well on easy linear domains (de Jonge 2022) - include high-opposition
and large domains. XL domains make `Preference.bids`, Bayesian models and per-round estimator logging slow.

## Analyzing / creating a domain

```python
from nenv import BidSpace, domain_loader
a, b = domain_loader("S_OppMed_BalMed_1")
space = BidSpace(a, b)
print(len(a.bids), space.calculate_opposition(), space.calculate_balance_score(), space.nash_point)
```

New domains: `domain_generator` (`RequestModel` + `CatalogManager().add(generate_random_domain, request)`), bundles via
`python generate_domains.py <bundle.yaml>`, or the Web UI. Own profiles: `generate_domain`. See
`docs/_sources/tutorials/domain_generation.rst.txt`. Generated domains are written into `domains/`.
The generator mostly reaches a low opposition (below 0.2; `MaxSamples` samples, then `DomainGenerationError`); for a
higher opposition, use the bundled `OppMed` / `OppHigh` domains.
Other platforms (Genius, GeniusWeb, NegMAS, NEGOTIATOR; same utilities): `generate_domains.py --platforms ...`
(generated in a temporary directory, written into `converted_domains/<platform>/<name>/`) or
`convert_domains.py <names/namespaces> --platforms ...`; Python: `domain_generator.DomainConverter`.
