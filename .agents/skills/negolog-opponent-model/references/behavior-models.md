# Modeling the opponent's behavior

The built-in opponent models (`opponent_models/`, `AbstractOpponentModel`) estimate the opponent's
**preferences**. An agent can also model the opponent's **behavior**: its concession curve, its next offer, its
strategy type, or how it reacts in repeated encounters (the survey of Baarslag et al. 2016 also lists the
acceptance strategy and the deadline/reservation value as learning targets). In NegoLog a behavior model lives
**inside the agent** (helper classes, e.g. `agents/AgentBuyog/Regression.py`), not as an `estimators` entry; the
estimator loggers do not evaluate it - write a logger for it (`negolog-logger`).

| Approach | What is learned, when | Examples (NegoLog / literature) |
| --- | --- | --- |
| Online, from the current session's observations | Concession curve / future utility fitted on the received offers during the session | `AgentBuyog` - power-curve regression of the opponent's best offers so far, leniency -> target near the estimated Kalai point (Fujita et al. 2017); `IAMhaggler` - Gaussian process regression predicting when and how much the opponent concedes (Williams et al. 2012) |
| Pre-learned (offline) model | Trained before the negotiation on collected sessions, then applied | Yesevi et al. (2023): LSTM / Transformer predict the utility of the opponent's next offer (trained offline on collected sessions; the opponent-utility features came from one selected estimator, since the opponent's preferences are unknown at run time; models not in NegoLog); `KBAgent` - knowledge base of past sessions, KDE over offers (Oshrat et al. 2009) |
| Opponent type prediction | Classify the opponent (e.g. strategy family), then switch / adapt the own strategy | Sengupta, Mohammad & Nakadai (2021): RL strategies with an opponent classifier and adaptive strategy switching (AAMAS) - see `negolog-agent/examples/rlboa/README.md` |
| Repeated negotiation (learning across sessions) | What worked against the same opponent before (`opponent_name`, `storage_dir`, `learning: true`) | `Rubick` (ANAC 2017 repeated), `LuckyAgent2022` (stop-learning bandit), `DreamTeam109Agent`, `ExploitAgent`, `ChargingBoul` (ANL learning challenge) - see `negolog-agent/references/learning.md` |

## Prior knowledge

Priors over the opponent's **preferences** (empirical prior from past negotiators, fixed-pie prior; Johnson &
Gratch 2021): [models.md](models.md), "Tuning and initialization". A knowledge base of past sessions that drives a
whole strategy (`KBAgent`, Oshrat et al. 2009) is covered in `negolog-agent/references/learning.md`.

## Time-series forecasting of the opponent's offers (Yesevi et al. 2023)

- Yesevi, Keskin, Doğru & Aydoğan (2023), *Time series predictive models for opponent behavior modeling in
  bilateral negotiations*, PRIMA 2022: LSTM and Transformer models predict the utility of the opponent's next
  offer from the offer history, trained offline; `HybridAgentWithOppModel` was the data-collecting baseline agent.
  The models are not in NegoLog.
- **Observable inputs only.** At run time the opponent's preferences are unknown, so the opponent-utility features
  came from **one selected estimator** (via the estimator loggers), not from the true preferences. Use the same
  estimator in the data run and inside the agent; true utilities are labels only. Data collection (session logs with
  one estimator + `EstimatedUtilityLogger`, read file by file): `negolog-logger`, "Data collection".
- Targets: the opponent's next offer utility (in the own and / or the estimated opponent utility), its concession
  curve, or the probability of an acceptable offer before the deadline. Inputs: received utilities, times, own
  offers, estimated opponent utilities.
- Baselines to beat: last value, linear trend, power curve (`AgentBuyog`), Gaussian process over time windows (`IAMhaggler`).
- Evaluate the forecaster itself (MAE / RMSE per time step, by held-out domain and opponent) with a logger; the
  estimator loggers evaluate only preference models.
- In an agent the prediction sets the target utility (do not concede below the predicted best offer), the
  acceptance (accept if no better offer is expected) or the end game (`negolog-agent`).

Practical notes:

- Behavior and preference models combine: AgentBuyog uses `BuyogOpponentModel` for preferences and a
  regression for concession; Rubick uses value frequencies plus the best utility received in earlier sessions.
- Offline models: build the dataset with a logger, split train/test **by domain and opponent** (not by session),
  load the trained model once (class-level cache).
- The agent must still work without history (`storage_dir=None`, `opponent_name=None`).
