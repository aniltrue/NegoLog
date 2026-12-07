# Example: discounted utilities

## Goal

The value of an agreement decreases with time: the discounted utility of an agreement at time t (with discount
factor d in (0, 1]) - the convention of Genius / ANAC 2011-2013 is `U * d ** t` [verify the exact form, also for the
reservation value]. Both the normal and the discounted utility are computed and logged.

## Literature

- ANAC 2011 introduced domains with discount factors: Fujita, Ito, Baarslag, Hindriks, Jonker, Kraus & Lin (2013),
  The Second Automated Negotiating Agents Competition (ANAC2011), in *Complex Automated Negotiations*, SCI 435 [web];
  Baarslag et al. (2013), Evaluating practical negotiating agents: results and analysis of the 2011 international
  competition, *Artificial Intelligence* 198, pp. 73-103 [web].
- Rubinstein (1982), alternating offers with discounting; Sandholm & Vulkan (1999) [repo: literature.md].

## Core changes

1. **Preference**: an optional `discount_factor` (profile JSON, default 1.0) and `get_discounted_utility(bid, t)`;
   decide whether the reservation value is discounted too.
2. **Session**: computes both utilities at agreement / failure (`AgentAUtility` stays the undiscounted one;
   new `AgentADiscountedUtility`, `AgentBDiscountedUtility`; product score and social welfare in both forms or
   clearly named).
3. **Domains / config**: discount factor per profile, or a config override (`discount_factor: Optional[float]`) to
   reuse existing domains.
4. **Time**: discounting uses the normalized time `t`; with round-based deadlines t = round / deadline.

## Agents

Built-in agents whose original implementations use the discount factor; in the ports it is fixed to "no discount":

| Agent | In the port | Connect to `preference.discount_factor` |
| --- | --- | --- |
| `CUHKAgent` | `self.discountingFactor = 1` in `initiate`; concession to the discounting factor kept | set it from the preference |
| `Caduceus`, `Caduceus2015` | `self.discountFactor = 1.` | set it from the preference |
| `HardHeaded` (`KLH.py`) | `self.discountF = 1.`, `ignoreDiscountThreshold = 0.9` kept | set it from the preference |
| `IAMhaggler` | class attribute `discounting_factor: float = 1.0`, used in its discounting function | set it from the preference |
| `NiceTitForTat` | local `discount_factor = 1.0` in the acceptance (`discount_bonus`) | read it from the preference |
| `RandomDance` | `self.discountFactor = 1.` | set it from the preference |
| `YXAgent` | `self.discountFactor = 1.0` | set it from the preference |
| `ParsAgent` | `withDiscount` forced to `False` | set it from the preference (d < 1) |
| `Gahboninho` | discount substituted by 1 in the equations (`IssueManager.py` docstring) | restore the terms from the original code |

Agents without such logic run unchanged (and may be disadvantaged - report it).

## Loggers

`TournamentSummaryLogger` (and the statistics) report both the undiscounted and the discounted utilities; graphs and
significance tests can take the utility column as a parameter. Session logs may add the discounted utility of each
offer.

## Tests (TDD)

- Discounted utility of a literal bid at t = 0, 0.5, 1 with d = 0.5 (hand-calculated).
- d = 1 (default): identical logs and results.
- Session result: discounted columns at agreement and at failure (reservation value convention).
- A discount-aware agent concedes faster with d < 1 (e.g. HardHeaded's discount threshold) - expected values from the
  original agent.

## Ask the user

Discount the reservation value? Profile field or config override? Which utility do the summaries rank by?
