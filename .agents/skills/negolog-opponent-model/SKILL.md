---
name: negolog-opponent-model
description: Design, implement, choose, tune or evaluate an opponent model in NegoLog - preference estimators (nenv.AbstractOpponentModel - frequentist, Bayesian, ML/LLM-based, argument-based) and behavior models (concession prediction, time-series forecasting of the opponent's offers, opponent type, repeated learning), including prior knowledge (empirical / fixed-pie priors) and tuning model parameters on collected data. Use when the user asks which opponent model to use in which setting, wants to build, initialize or tune one (window size, prior, opposite start, genetic algorithm on a dataset), wants to predict the opponent's next offer, wants the definitions of RMSE, Pearson, Spearman, Kendall, sMAPE and the estimator loggers, or wants to compare models fairly.
---

# Opponent model development

Load the `negolog` skill first. An opponent model estimates the opponent's **preferences** (issue weights and value
evaluations) from its offers. It is independent of the strategy, so NegoLog can evaluate it as a configured
*estimator* while any agents negotiate. Modeling the opponent's **behavior** (concession curve, next offer, type,
reaction over repeated sessions) is done inside an agent: [references/behavior-models.md](references/behavior-models.md).

| Need | Read |
| --- | --- |
| Metric definitions (RMSE, Pearson, Spearman, Kendall, sMAPE) and what each estimator logger measures | [references/metrics.md](references/metrics.md) |
| Families (frequentist, Bayesian, ML/LLM, argument-based), built-in models, which helps in which setting, window size, initialization (uniform / opposite / prior) | [references/models.md](references/models.md) |
| Behavior models: online (Buyog, IAMhaggler), time-series forecasting (Yesevi), opponent type, repeated learning | [references/behavior-models.md](references/behavior-models.md) |
| pytest tests of a model | [references/testing.md](references/testing.md) |

## Choosing a model (default answer first)

- **Default: `ClassicFrequencyOpponentModel`** (HardHeaded) or another frequency model - cheap, scales to XL,
  accurate when the opponent concedes on less important issues first.
- Few offers / short (human-like) deadlines: `ConflictBasedOpponentModel` (orderings) or `BayesianOpponentModel`
  (small domains only; expensive).
- Larger domains with a conceding opponent: `StepwiseCOMBOpponentModel` / `ExpectationCOMBOpponentModel` /
  `RegressionCOMBOpponentModel` (scalable Bayesian).
- Noisy or random opponents: `WindowedFrequencyOpponentModel` - its window (25, from the paper) suits long
  sessions; for short round deadlines use a smaller window (models.md, "Tuning and initialization").
- Dialogue / arguments available (human-agent): argument-based extensions (Nazari 2015, Doğru 2025); LLM-based
  estimation (Kuru 2025) - not built in.
- Known (real-life) domains with prior knowledge (e.g. salary, job, holiday): a Bayesian model with an empirical
  (past negotiators) or fixed-pie prior (Johnson & Gratch 2021); abstract / generated domains: uniform start
  (models.md, "Tuning and initialization").
- Hardliners that repeat one bid give little information to **any** model - say so instead of tuning.

Settings and evidence: [references/models.md](references/models.md), "When which model has the advantage". Do not
claim one model is "best" in general - evaluate on the user's setting (next section) and cite Baarslag et al.
2013/2016 for the general picture.

## Workflow for a new model

1. Find the closest existing model (`catalog.py --kind models`, `references/models.md`) and the survey family it
   belongs to (Baarslag et al. 2016). State the assumption your model makes about opponent behavior.
2. Implement from [assets/opponent_model_template.py](assets/opponent_model_template.py):
   - `__init__(self, reference)` calls `super().__init__(reference)` (models may use the constructor), `name`,
     `update(bid, t)`; write estimates into `self._pref` (`self._pref[issue] = w`, `self._pref[issue, value] = v`)
     and call `self._pref.normalize()`.
   - The estimate must be valid after **any** number of updates, including zero (uniform start by default;
     opposite or prior-based starts: models.md, "Tuning and initialization").
   - Keep `update` cheap: it runs on every received offer, for every agent and every configured model.
   - Randomness (sampling, ML / GA-based models): seed it from `random` / `numpy.random`, which the tournament seeds
     per session, e.g. `random.Random(random.getrandbits(64))` or `random_state=random.getrandbits(32)` - see
     `negolog-agent/references/learning.md`, "Seeds and reproducibility".
3. Smoke test as an estimator next to a baseline model:
   `python .agents/skills/negolog/scripts/quick_run.py --agents BoulwareAgent HardHeaded ConcederAgent --estimators my_models.MyModel ClassicFrequencyOpponentModel`
   pytest tests: [references/testing.md](references/testing.md) and
   [assets/test_opponent_model_template.py](assets/test_opponent_model_template.py) (ask / remember per `AGENTS.md`).
4. Evaluate fairly (below), then optionally use it inside an agent (`negolog-agent`, "Opponent model in the strategy").

## Fair evaluation protocol

1. **Run the negotiations once** with a diverse agent population (time-based, hardliner, tit-for-tat, random, ANAC
   winners) and domains of several sizes/oppositions (see `negolog-experiment`).
2. **Evaluate models by replay** on exactly the same sessions - no agent re-run, identical offers for all models:
   `python run.py <config.yaml> --replay --estimators my_models.MyModel ClassicFrequencyOpponentModel BayesianOpponentModel`
3. Loggers ([references/metrics.md](references/metrics.md)): `EstimatorOnlyFinalMetricLogger` (final
   RMSE/Spearman/Kendall/Pearson, cheap), `EstimatorMetricLogger` (curves over time - learning speed; costly on
   XL), `EstimatorStatisticalTestLogger` (significance, crossed bootstrap + Holm),
   `EstimatorDomainCorrelationLogger` (does accuracy depend on size/opposition?), `EstimatedParetoLogger` (Pareto
   frontier precision/recall/F1 - what matters for bid selection).
4. Report: mean ± std per model, per opponent type and per domain group; note that ranking metrics (Spearman,
   Kendall) matter for bid selection more than RMSE.

Programmatic check of one estimate: `model.calculate_error(opponent_preference)` ->
`(rmse, spearman, kendall, pearson, smape)`.

## Learned / data-driven models and tuning on data

A model may load trained parameters (e.g. a regressor trained on a dataset collected by a logger - `negolog-logger`,
"Data collection"; time-series forecasting in [references/behavior-models.md](references/behavior-models.md)). Load once (class-level cache) instead of
on every construction; split training/test data by domain and opponent.

**Tuning a model's parameters on collected data.** Doğru, Keskin & Aydoğan (2025) tuned the parameters of their
opponent model with a genetic algorithm on a collected human negotiation dataset. The same works in NegoLog for any
model with parameters (window size, learning rates, priors, thresholds):

1. **Collect sessions** of the target setting once: a tournament with its deadline, domains and opponent
   population (e.g. `Human` domains, 20 rounds), or existing session logs. Keep held-out domains / opponents.
2. **Fitness without re-running agents**: feed the logged offers of each session to a candidate model and score
   the final estimate against the true preference (`calculate_error`), averaged over the sessions:

   ```python
   import os
   from nenv.Preference import domain_loader
   from nenv.SessionReplay import SessionReplay
   from nenv.utils import LogTable

   def fitness(model_class, params, result_dir) -> float:      # mean Spearman of AgentA's model of AgentB
       candidate = type("Candidate", (model_class,), params)    # parameters are class attributes
       results = LogTable.load(f"{result_dir}/results.csv", "CSV").to_data_frame("TournamentResults")
       scores = []
       for row in results.to_dict("records"):
           pref_a, pref_b = domain_loader(str(row["DomainName"]))
           session_path = os.path.join(result_dir, "sessions", os.path.basename(row["FilePath"]))
           log = LogTable.load(session_path, "CSV").to_data_frame("Session")
           model = candidate(pref_a)
           for offer in log[(log["Who"] == "B") & (log["Action"] == "Offer")].to_dict("records"):
               model.update(SessionReplay.parse_bid(offer["BidContent"]), offer["Time"])
           scores.append(model.calculate_error(pref_b)[1])
       return sum(scores) / len(scores)
   ```

   Use both sides (AgentB's model of AgentA likewise), the metric that matters for the use (Spearman / Kendall for
   bid selection, RMSE for utilities) or a weighted mix, and the estimate at several times if learning speed
   matters.
3. **Search** with a genetic algorithm (or grid / random search for few parameters) on the training sessions,
   then report the tuned and the default parameters on the held-out sessions with the fair evaluation protocol
   above (replay with `EstimatorOnlyFinalMetricLogger`, `EstimatorStatisticalTestLogger`).
4. Ship the tuned values as class attributes of a subclass with its own `name` (do not change the built-in model)
   and cite where they come from.

An LLM-based estimator (Kuru et al. 2025) must cache / rate-limit its calls: `update` runs on every offer.
