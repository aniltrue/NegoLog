# Built-in agents and opponent suites

Test against **different strategy types**, not just many agents. Use the class names below in `agents`. Source of
each row: the agent's docstring (`python .agents/skills/negolog/scripts/catalog.py --kind agents`); read it before
relying on a detail.

## All built-in agents (38)

Columns: **OM** = models the opponent inside the strategy (P = preferences, e.g. frequency/Bayesian; C = concession /
behavior, e.g. regression, GP, statistics). **Rnd** = uses randomness (decisions change with the seed / repeat).
**Learn** = learns across sessions with `learning: true`.

| Agent | Origin | Type | OM | Rnd | Learn | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| `BoulwareAgent` | Faratin 1998 | Time-based (slow) | - | - | - | Baseline |
| `ConcederAgent` | Faratin 1998 | Time-based (fast) | - | - | - | Baseline |
| `LinearAgent` | Faratin 1998 | Time-based (linear) | - | - | - | Baseline |
| `HybridAgent` | Keskin 2021 | Time + behavior (TFT window) | - | - | - | Human-agent baseline |
| `HybridAgentWithOppModel` | Keskin 2021 ext. | Hybrid + Nash-product bid selection | P | - | - | Baseline in Yesevi 2023, Doğru 2025 |
| `CBOMAgent` | Keskin 2023 | Hybrid + conflict-based model | P | - | - | Human-agent |
| `MICROAgent` | ANL 2023 IU 2nd | Rank-based reciprocal (concede only if the opponent does) | - | x | - | Strong simple benchmark (de Jonge 2022) |
| `AgentK` | ANAC 2010 1st | Adaptive concession to the opponent's expected max | C | x | - | Probabilistic acceptance |
| `Yushu` | ANAC 2010 2nd | Conservative, remaining-rounds estimate | C | x | - | |
| `Nozomi` | ANAC 2010 3rd | Value-by-value moves, compromise limit | C | x | - | |
| `HardHeaded` | ANAC 2011 1st | Hardliner, concedes at the end | P | x | - | |
| `Gahboninho` | ANAC 2011 2nd | Pressure; stubborn if the opponent concedes | P+C | x | - | |
| `CUHKAgent` | ANAC 2012 1st | Adaptive concession degree | P+C | x | - | |
| `AgentLG` | ANAC 2012 2nd | Descending bids, slow extension | P | - | - | |
| `IAMhaggler` | ANAC 2012 Nash 1st | Predicts the opponent's concession (Gaussian process) | C | x | - | Slow (GP fits) |
| `Atlas3Agent` | ANAC 2015 1st (IU & Nash) | Relative-utility search, ESS-based lower limit | P | x | - | Originally multilateral |
| `ParsAgent` | ANAC 2015 IU 2nd | Hybrid time / random / frequency | P | x | - | Low agreement in short deadlines |
| `RandomDance` | ANAC 2015 IU 3rd | Random choice among weighted opponent functions | P | x | - | Stochastic |
| `Kawaii` | ANAC 2015 finalist | Threshold `1 - 0.2 t^2`, SA search | - | x | - | |
| `AgentBuyog` | ANAC 2015 finalist | Regression of the opponent's concession + Kalai | P+C | x | - | |
| `Caduceus` | ANAC 2016 IU 1st | **Meta-agent**: portfolio of ParsAgent, RandomDance, Kawaii, Atlas3, Caduceus2015 | P | x | - | Slow; stochastic expert voting |
| `Caduceus2015` | sub-agent of Caduceus | Counter offers around the estimated Nash bid | P | x | - | |
| `ParsCatAgent` | ANAC 2016 IU 2nd | Random bids around a piecewise target | - | x | - | |
| `YXAgent` | ANAC 2016 IU 2nd | Fixed threshold 0.8, frequency check | P | x | - | Hardliner-like |
| `PonPokoAgent` | ANAC 2017 IU 1st | Random one of five bidding patterns | - | x | - | Stochastic |
| `AgentKN` | ANAC 2017 Nash 2nd | SA search + frequency score | P | x | - | Slow on large domains |
| `Rubick` | ANAC 2017 IU 3rd | Randomized Boulware, lower bound = best received | P | x | x | Low agreement in short deadlines |
| `AgentGG` | ANAC 2019 IU 1st | Importance maps for own and opponent preferences | P | x | - | Designed for preference uncertainty |
| `SAGAAgent` | ANAC 2019 IU 3rd | Time-based; GA estimates its own preferences | - | x | - | See "Preference uncertainty" below |
| `AhBuNeAgent` | ANAC 2020 IU 1st | Similarity maps, time-based concession | P | x | - | Designed for preference uncertainty |
| `DreamTeam109Agent` | ANL 2022 IU & SW 1st | Hardliner over top bids | - | x | x | |
| `ChargingBoul` | ANL 2022 IU 2nd | Boulware with growing randomness | - | x | x | |
| `Agent007` | ANL 2022 SW 2nd | Random then issue-by-issue | P | x | - | Does not learn |
| `LuckyAgent2022` | ANL 2022 participant | BOA + bandit stop-learning | P | x | x | |
| `ExploitAgent` | ANL 2023 IU 1st | Quarter-circle goals, ANL frequency model | P | x | x | |
| `AntHeartAgent` | ANL 2023 SW 1st | MiCRO extension (MaCRO steps) | P | x | x | |
| `KBAgent` | Oshrat 2009 | Knowledge base of past human negotiations (KDE) | C | - | - | Human-agent; built for `Human` domains |
| `NiceTitForTat` | Baarslag 2013 | Tit-for-tat towards Nash, Bayesian model | P | x | - | Slow (Bayesian) on large domains |

Abbreviations: IU = individual utility category, SW = social welfare, Nash = Nash product category, ANL = Automated
Negotiation League (ANAC 2022+).

Caveat on **Rnd**: `AgentGG`, `AgentK`, `AgentKN`, `AhBuNeAgent`, `Atlas3Agent`, `Caduceus`, `CUHKAgent`,
`Gahboninho`, `HardHeaded`, `Kawaii`, `NiceTitForTat`, `Nozomi`, `SAGAAgent` and `Yushu` use their own
`random.Random()` objects, as their original implementations did (which also fixed the seeds of these objects). In
NegoLog these objects are not seeded by the tournament `seed`, so the sessions of these agents are not exactly
reproducible; a `NOTE` comment marks each such line in the agent code. Do not change the agents; use `repeat` >= 3 and
report means. Agents without an `x` are deterministic.

## Which competition years fit which setting

- **Plain bilateral negotiation** (alternating offers, deadline, no learning): ANAC 2010 is the closest to the
  NegoLog protocol - use its top three together: `AgentK`, `Yushu`, `Nozomi`. ANAC 2011-2012 (`HardHeaded`,
  `Gahboninho`, `CUHKAgent`, `AgentLG`, `IAMhaggler`) are also bilateral (they had discount factors / reservation
  values). ANAC 2015-2017 were multilateral; their agents are adapted to bilateral.
- **Learning / repeated negotiation**: ANL 2022 and 2023 were built for it - use the top agents together:
  `DreamTeam109Agent`, `ChargingBoul`, `LuckyAgent2022` (2022), `ExploitAgent`, `AntHeartAgent`, `MICROAgent`
  (2023); `Agent007` (2022) does not learn. `Rubick` (ANAC 2017) also learns across sessions.
- **Preference uncertainty** (ANAC 2019-2020): `AgentGG`, `SAGAAgent`, `AhBuNeAgent`. NegoLog gives every agent its
  real preferences, so they run with full information unless enabled (below).
- **Human-agent / short negotiations**: `KBAgent`, `HybridAgent`, `CBOMAgent`, `HybridAgentWithOppModel`.

### Preference uncertainty: SAGAAgent

`SAGAAgent` estimates its own preferences with a Genetic Algorithm (`agents/SAGA/GeneticAlgorithm.py`), but this is
**disabled by default**. To study it, enable the commented lines in `SAGAAgent.initiate` (create `GeneticAlgorithm`,
`self.pref = ga.estimate_preferences()`) and remove `self.pref = self.preference` - in a copy/sub-class in the user's
own module with a new `name`, not in the built-in agent. The estimate is slower (GA in `initiate`). Tested:

```python
from agents import SAGAAgent
from agents.SAGA.GeneticAlgorithm import GeneticAlgorithm

class SAGAWithGA(SAGAAgent):
    @property
    def name(self):
        return "SAGAWithGA"

    def initiate(self, opponent_name):
        super().initiate(opponent_name)
        self.pref = GeneticAlgorithm(self.preference).estimate_preferences()
```

## Suites

An agent can be in several suites and several groups (e.g. `HardHeaded` is a hardliner, an ANAC 2011
winner and a classic bilateral agent); combine suites by the purpose and remove duplicates.

| Suite | Agents | Use |
| --- | --- | --- |
| Smoke (fast) | `BoulwareAgent`, `ConcederAgent`, `HardHeaded`, `MICROAgent`, `NiceTitForTat` | Development loop, 3 small domains |
| Baselines (always include) | `BoulwareAgent`, `ConcederAgent`, `LinearAgent`, `MICROAgent` | Reference points; MiCRO is a strong simple benchmark (de Jonge 2022) |
| Classic bilateral (ANAC 2010-2012) | `AgentK`, `Yushu`, `Nozomi`, `HardHeaded`, `Gahboninho`, `CUHKAgent`, `AgentLG`, `IAMhaggler` | Plain bilateral benchmark; closest protocol |
| Hardliners | `HardHeaded`, `DreamTeam109Agent`, `YXAgent`, `Gahboninho`, `AgentLG` | Exploitation resistance; agreement under pressure |
| Reciprocal / behavior-based | `NiceTitForTat`, `HybridAgent`, `MICROAgent`, `AntHeartAgent`, `Nozomi` | Does your agent trigger cooperation? |
| Concession modeling (predict the opponent) | `IAMhaggler`, `AgentK`, `Yushu`, `CUHKAgent`, `AgentBuyog`, `Gahboninho` | Adaptive opponents that react to your concession |
| Preference-model users | `HybridAgentWithOppModel`, `CBOMAgent`, `ExploitAgent`, `Caduceus2015`, `AgentKN`, `Atlas3Agent`, `NiceTitForTat` | Pareto/Nash-seeking behavior |
| Meta / portfolio | `Caduceus` (and its experts: `ParsAgent`, `RandomDance`, `Kawaii`, `Atlas3Agent`, `Caduceus2015`) | Ensemble strategies; compare a meta-agent with its experts |
| Stochastic | `PonPokoAgent`, `RandomDance`, `ChargingBoul`, `Agent007`, `ParsCatAgent` | Robustness to noise; opponent models suffer here |
| Learning (with `learning: true`, `repeat` > 1) | `DreamTeam109Agent`, `ChargingBoul`, `LuckyAgent2022`, `ExploitAgent`, `AntHeartAgent`, `Rubick` | Repeated negotiation (ANL 2022-2023) |
| Preference uncertainty | `AgentGG`, `SAGAAgent` (GA enabled), `AhBuNeAgent` | Own-preference estimation |
| Human-like (`domains: [Human]`, ~20 rounds) | `KBAgent`, `HybridAgent`, `CBOMAgent`, `BoulwareAgent`, `ConcederAgent`, `RandomDance`, `AgentGG` | Avoid agents with very low agreement in 20 rounds (e.g. HardHeaded, CUHKAgent, Rubick, SAGAAgent, ParsAgent) |
| ANAC winners | `AgentK` (2010), `HardHeaded` (2011), `CUHKAgent` (2012), `Atlas3Agent` (2015), `Caduceus` (2016), `PonPokoAgent` (2017), `AgentGG` (2019), `AhBuNeAgent` (2020), `DreamTeam109Agent` (ANL 2022), `ExploitAgent` (ANL 2023) | Literature comparability |

Notes:

- Slow agents on large domains / long deadlines: `AgentKN`, `IAMhaggler` (GP fits), `Caduceus` (portfolio),
  `NiceTitForTat`/`BayesianOpponentModel`-based ones. Start without them while iterating.
- An RL/learning agent must be tested on opponents **not** used for training.
- Do not mix the purposes: e.g. a learning experiment with non-learning opponents only tests adaptation to fixed
  strategies - say so.
