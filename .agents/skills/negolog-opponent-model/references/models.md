# Preference models: families, built-in models, when each helps

Use `python .agents/skills/negolog/scripts/catalog.py --full <Class>` for the full description and citation.
Behavior models (concession, next offer, opponent type, repeated learning): [behavior-models.md](behavior-models.md).

## Families

| Family | Idea | Built-in | Literature |
| --- | --- | --- | --- |
| Frequentist (heuristic) | Values the opponent repeats are preferred; issues it keeps unchanged are important (opponent concedes on less important issues first) | Classic, Smith, CUHK, GeniusWeb, ANL, Buyog, Gahboninho, Windowed, ConflictBased (orderings from pairwise comparisons) | van Krimpen 2013; Tunalı 2017; Keskin 2023 |
| Bayesian | Hypotheses over issue-weight orderings and value shapes, updated with a likelihood of each offer (concession assumption); a prior can be given | Bayesian, Stepwise/Expectation/Regression COMB | Hindriks & Tykhonov 2008; Chang & Fujita 2024 |
| ML-based | A learned function from the offer history (or dialogue) to the preference; includes LLMs | none (template: "Learned / data-driven models" in `SKILL.md`) | Kuru et al. 2025 (first LLM-based preference estimation from offer histories) |

**Extra information sources** (orthogonal to the family): in human-agent negotiation the opponent's **arguments /
preference statements** can refine the estimate - Nazari et al. (2015) combine an offer-based (frequentist)
heuristic with sentiment of preference statements (issue weights only); Doğru et al. (2025) extend the windowed
frequentist model with argument types extracted from dialogues; Konishi et al. (2026, arXiv 2604.15687) turn
LLM-parsed utterances into a likelihood inside a Bayesian model (multi-party). Chawla et al. (2022, Findings of NAACL, arXiv 2205.00344) predict the opponent's
**priority order** of the issues from a partial dialogue with a BERT/RoBERTa-based hierarchical ranker (supervised,
pairwise ranking loss; CaSiNo, adapted with DealOrNoDeal and argument data; metrics EMA, Top-1, NDCG@3; code
github.com/kushalchawla/opponent-modeling).

## Built-in models

| Model | Family / assumption | Strengths | Weaknesses | Source |
| --- | --- | --- | --- | --- |
| `ClassicFrequencyOpponentModel` | Frequency: unchanged issues are important; frequent values preferred | Fast, robust default; HardHeaded's learner | Fooled by random bidders; needs several offers | van Krimpen 2013 |
| `SmithFrequencyOpponentModel` | Frequency (Agent Smith, ANAC 2010): value = count / offers, issue weight = count of its most offered value | Simple; Genius implementation | Values not max-normalized; same assumption as frequency | van Galen Last 2012 |
| `CUHKOpponentModel` | Value counts, equal issue weights, frozen after 100 distinct bids | CUHKAgent's model | No issue weights | Hao & Leung 2014 |
| `GeniusWebFrequencyOpponentModel` | GeniusWeb default (equal issue weights, value = freq/total) | Reference implementation | No issue weights | GeniusWeb; LuckyAgent2022 |
| `ANLFrequencyOpponentModel` | ANL 2022 template frequency model | Used by ANL 2022/23 top agents | Same assumption as frequency | Renting 2022 |
| `BuyogOpponentModel` | Frequency with a learning rate decreasing over time | Learns mostly from the early offers | Ignores late offers; same assumption as frequency | Fujita 2017 (AgentBuyog) |
| `GahboninhoOpponentModel` | Distinct offers only; insisted issues important | Robust to repetition | Assumes the first offer holds the best values | Ben Adar 2013 |
| `WindowedFrequencyOpponentModel` | Compares windows; updates only on concession + significant distribution change | Noise-robust | Slow start (needs windows) | Tunalı 2017; params Sanchez-Anguix 2021 |
| `BayesianOpponentModel` | Hypotheses over weight orderings and value shapes | Learns from few offers | Expensive; small domains | Hindriks & Tykhonov 2008 |
| `StepwiseCOMBOpponentModel` | Scalable Bayesian; utility should decrease step by step | Scales; principled | Assumes concession | Chang & Fujita 2024 |
| `ExpectationCOMBOpponentModel` | Utility of latest bid vs. expected utility of earlier bids | As above | As above | Chang & Fujita 2024 |
| `RegressionCOMBOpponentModel` | Linear trend of bid utilities (window) | Captures trend | As above | Chang & Fujita 2024 |
| `ConflictBasedOpponentModel` | Orderings from pairwise offer comparisons (earlier offer preferred) | Rankings, short negotiations, human-agent | Exact utilities less accurate | Keskin 2023 |

## When which model has the advantage (general picture)

Findings of the cited studies, not universal rankings - confirm on the user's setting (`SKILL.md`, fair
evaluation).

| Setting | Tends to help | Evidence |
| --- | --- | --- |
| Agent-agent, many offers (e.g. `deadline_round` >= 100), conceding opponents | Frequency / value models (Classic, ANL, CUHK, ...) | Baarslag et al. 2013: close to a perfect model in outcome; the Bayesian model was weaker there |
| Noisy or non-monotonic opponents (silent, selfish, random moves) | `WindowedFrequencyOpponentModel` | Tunalı et al. 2017 |
| Few offers: human-agent, short round deadlines | `ConflictBasedOpponentModel`; Windowed with a smaller window (below); frequency models remain competitive | Keskin et al. 2023; Doğru et al. 2025; Kuru et al. 2025 |
| Dialogue / arguments available (human-agent) | Argument-based extensions of a frequentist model | Nazari et al. 2015; Doğru et al. 2025 |
| Many opponent strategies, larger domains | COMB models | Chang & Fujita 2024 |
| Known (real-life) domains, prior knowledge available; few offers | Bayesian model with an informed prior | Johnson & Gratch 2021 (human-agent salary negotiation: frequentist better with a uniform prior, Bayesian better with an empirical or fixed-pie prior); Hindriks & Tykhonov 2008 (prior supported) |
| Balanced or small domains with moderate opposition | LLM-based estimation | Kuru et al. 2025 |
| High opposition, utility concentrated on few issues | Frequency models competitive or better than LLMs | Kuru et al. 2025 |
| Hardliners repeating one bid | No model learns much - say so instead of tuning | - |

## Tuning and initialization

- **Window size (Windowed)**: `window_size = 25` (with `alpha = 5`, `beta = 3`) follows Sanchez-Anguix et al.
  (2021), i.e. agent-agent sessions with many offers (the original paper, Tunalı et al. 2017, used `alpha = 10`,
  `beta = 5`, `gamma = 0.25`; the code follows its Algorithm 1 and Eq. 1-3). Issue weights are first updated after `2 * window_size`
  received offers, so with 25 nothing changes in sessions shorter than 50 opponent offers. The window size can be
  adapted to the round deadline (e.g. human-like 20 rounds) with a subclass. Keep in mind how the test behaves
  (as in the paper, Algorithm 1): the chi-square compares the Laplace-smoothed value frequencies
  `(1 + count) / (n_values + window_size)` of the two windows, so the test is **conservative** and the issue
  weights are updated **rarely** - only large distribution changes are significant. This is intended by the
  model: it is designed not to be misled by the stochastic fluctuations of the opponent's offers, and it reacts
  only to clear changes in the opponent's strategy (Tunalı et al. 2017). Do not "fix" it in the built-in model. With 5 values, a complete switch of the offered value is significant from a window of about 15
  (p = 0.018; window 10: p = 0.12, window 5: p = 0.57), while switching half of the window is not significant
  even at 50. With small windows the issue weights may therefore stay uniform (only the value weights learn);
  check `model.issues[issue].weight` after a few sessions before relying on a smaller window:

  ```python
  class ShortWindowedFrequencyOpponentModel(WindowedFrequencyOpponentModel):
      window_size: int = 5
      @property
      def name(self) -> str:
          return "Windowed Frequency Opponent Model (window 5)"
  ```

- **Start estimate**: `reference` is the agent's **own** preference; `super().__init__(reference)` sets
  `self._pref = EstimatedPreference(reference)` with the default **uniform** start. Alternatives:
  - **Opposite (inverse) start - do not recommend it.** Baarslag et al. (2013) use an *Opposite Model*
    (opponent utility = 1 - own utility) as a theoretical **baseline** ("a good initial guess"); NegoLog has
    `EstimatedPreference(reference, "Opposite")` as a baseline mode. Never propose it on your own. If the user
    asks for it, state the reservations:
    - It exploits how benchmark domains are built: NegoLog / Genius domains are deliberately designed with
      opposed preferences to create conflict, so the gain partly reflects the benchmark, not opponent learning.
    - It is not realistic: would we start a real negotiation assuming the other side is our exact opposite? We do
      not know the opponent, so its preferences are unknown - a **uniform** start is the safer and more realistic
      default.
    - It is not always beneficial: in one Fitness domain it halved the initial RMSE but gave slightly negative
      rank correlations, so it can hurt bid ordering.
    If used anyway: report it as an explicit design choice, compare with the uniform start, and evaluate on
    domains of different opposition (`EstimatorDomainCorrelationLogger`).
  - **Prior knowledge - recommended for known (real-life) domains.** A Bayesian model can start from an informed
    prior instead of a uniform one (Hindriks & Tykhonov 2008 allow it). Johnson & Gratch (2021) compared, in
    501 agent-vs-human salary negotiations (IAGO; salary, bonus, stock options, vacation; participants chose
    their own issue weights), Kendall-tau accuracy of the issue ranking at the end of the negotiation:
    - uniform prior: the frequentist model (Nazari et al. 2015, offers + preference statements) was better than
      the Bayesian one - consistent with agent-agent results (Baarslag et al. 2013);
    - **empirical prior** (distribution of preferences of past human negotiators in the same task): best;
    - **fixed-pie prior** (the opponent wants the same as we do - the common human bias, Bazerman & Neale
      1983): also better than frequentist and uniform. Both priors helped most when the participant's
      preferences were close to the agent's, but were still better than uniform for dissimilar participants.
    Their reasoning: real-world preferences have regularities (environment, shared goals and culture - e.g. in a
    salary negotiation most people care most about salary), whereas benchmark evaluations use random or
    constructed preferences, which hides the benefit of priors. Their conclusion: with ample data the prior
    matters little (frequentist models do well); with little data and a prior, use the prior.
    Where the prior comes from:
    - data from earlier negotiations in the same domain (empirical prior; e.g. a knowledge base as in
      `KBAgent`, Oshrat et al. 2009) - split train/test by opponent;
    - common knowledge of a domain with a real-life meaning (NegoLog `Human` domains such as `JobCandidate`,
      `domainJobInterview`, `domainHoliday`, `Craigslist`).
    Unlike the opposite start, such a prior reflects knowledge about the domain or about people, not how a
    benchmark was constructed. The same holds for fixed-pie (`EstimatedPreference(reference, "Same")`): it is
    justified only where shared preferences are realistic, not in benchmark domains built to be opposed. In
    abstract or generated domains (`IssueA` / `ValueB`, `Small` ... `XLarge`) there is nothing to base a prior
    on - start uniform. In `BayesianOpponentModel` a prior is set in a subclass via the hypothesis
    probabilities (`fWeightHyps`, `fEvaluatorHyps`, key `"Prob"`). Report the prior and its source, and compare
    with the uniform start.

## General findings to cite

See `negolog/references/literature.md` section 5: taxonomy and comparison in the survey of Baarslag et al. (2016,
JAAMAS); accuracy metrics and their link to outcomes in Baarslag et al. (2013, WI-IAT); metric definitions in
[metrics.md](metrics.md). All frequency models rely on the opponent conceding mostly on unimportant issues -
against random or non-conceding opponents every model degrades; report results per opponent type.
