Your First Opponent Model
=========================

An opponent model estimates the opponent's preferences from the received offers. In NegoLog, opponent models are
independent of the agents: you can evaluate a model directly in Python, or attach it to all agents of a tournament and
measure how well it estimates each opponent.

The opponent model interface
----------------------------

Each opponent model extends :class:`~nenv.OpponentModel.AbstractOpponentModel`:

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Member
     - Description
   * - ``__init__(reference)``
     - The constructor receives the agent's own preference, which only provides the domain information. Call
       ``super().__init__(reference)`` first; it creates the estimated preferences (``self._pref``).
   * - ``name`` (property)
     - A unique name of the model. It is used as the namespace of the model in the logs.
   * - ``update(bid, t)``
     - Called when a bid is received from the opponent, with the normalized time ``t``.
   * - ``preference`` (property)
     - Returns the estimated preferences (:class:`~nenv.EstimatedPreference.EstimatedPreference`). The default returns
       ``self._pref``; override it to update the estimation lazily (only when it is needed).

The estimated preferences start from **uniform** weights: equal issue weights and value weights of 1, i.e., all bids
have the same utility. Change the weights via indexing:

.. code-block:: python

   self._pref[issue] = 0.4                 # Issue weight
   self._pref[issue, value] = 0.7          # Value weight
   self._pref.normalize()                  # Issue weights sum to 1, value weights in [0, 1]

Step 1: Implement the model
---------------------------

The model below counts how many times the opponent offers each value. Frequently offered values are assumed to be
preferred. An issue is assumed to be important if the opponent insists on the same value, so its weight is the share
of its most frequent value. Save it as ``my_opponent_model.py``:

.. code-block:: python

   from typing import Dict

   from nenv import Bid, Issue, Preference
   from nenv.OpponentModel import AbstractOpponentModel


   class MyFrequencyOpponentModel(AbstractOpponentModel):
       """
           **My Frequency Opponent Model**:
               The value weights are proportional to how many times the opponent has offered each value. An issue is
               considered more important if the opponent insists on the same value; thus, the issue weight is
               proportional to the share of its most frequent value.
       """
       value_counts: Dict[Issue, Dict[str, int]]   #: Number of times each value is offered
       number_of_offers: int                       #: Number of received offers

       def __init__(self, reference: Preference):
           super().__init__(reference)

           self.number_of_offers = 0
           self.value_counts = {issue: {value: 0 for value in issue.values} for issue in reference.issues}

       @property
       def name(self) -> str:
           return "My Frequency Opponent Model"

       def update(self, bid: Bid, t: float):
           self.number_of_offers += 1

           for issue, value in bid:
               self.value_counts[issue][value] += 1

           # Update the estimated preferences
           for issue in self._pref.issues:
               counts = self.value_counts[issue]

               self._pref[issue] = max(counts.values()) / self.number_of_offers

               for value in issue.values:
                   self._pref[issue, value] = counts[value] + 1.  # +1 avoids zero weights for unseen values

           self._pref.normalize()  # Issue weights sum to 1, value weights are in [0, 1]

Step 2: Evaluate it directly
----------------------------

You do not need a tournament to test a model. Feed it a sequence of offers and compare the estimation with the real
preferences of the opponent via :meth:`~nenv.OpponentModel.AbstractOpponentModel.calculate_error`.
Save the following as ``evaluate_model.py`` and run it:

.. code-block:: python

   from nenv import domain_loader
   from opponent_models import ClassicFrequencyOpponentModel
   from my_opponent_model import MyFrequencyOpponentModel

   my_preference, opponent_preference = domain_loader("S_OppMed_BalMed_1")

   models = [MyFrequencyOpponentModel(my_preference), ClassicFrequencyOpponentModel(my_preference)]

   # A simple conceding opponent: it offers its bids from the best to the worst
   offers = opponent_preference.bids[:40]

   for i, bid in enumerate(offers):
       for model in models:
           model.update(bid, t=i / len(offers))

   for model in models:
       rmse, spearman, kendall, pearson, smape = model.calculate_error(opponent_preference)
       print(f"{model.name:35s} RMSE: {rmse:.3f}  Spearman: {spearman:.3f}  Kendall: {kendall:.3f}  Pearson: {pearson:.3f}")

.. code-block:: text

   My Frequency Opponent Model         RMSE: 0.104  Spearman: 0.985  Kendall: 0.908  Pearson: 0.986
   Classic Frequency Opponent Model    RMSE: 0.097  Spearman: 0.975  Kendall: 0.867  Pearson: 0.976

Only the evaluation code knows ``opponent_preference``; the model only observes the offers. ``calculate_error``
compares the utilities of all bids under the real and the estimated preferences: lower RMSE and higher correlations
are better (see :doc:`../user_guide/results`).

.. note::

   This synthetic opponent is overly cooperative: it reveals its preferences by offering its best bids in order. Real
   opponents are strategic, so evaluate the models against real agents in a tournament.

Step 3: Evaluate it in a tournament
-----------------------------------

List the model in ``estimators``. It observes the received offers of each agent in each session, and the estimator
logger compares its estimations with the opponent's real preferences:

.. code-block:: yaml

   agents:
     - BoulwareAgent
     - ConcederAgent
     - HardHeaded
   domains: ["NoNoise_S_OppMed_BalZero_2", "S_OppMed_BalMed_1"]
   deadline_round: 100
   estimators:
     - my_opponent_model.MyFrequencyOpponentModel
     - ClassicFrequencyOpponentModel
     - BayesianOpponentModel
   loggers:
     - EstimatorMetricLogger
   result_dir: results/my_opponent_model
   seed: 42

``results/my_opponent_model/opponent model/`` contains:

- ``estimator_summary.xlsx``: The average and standard deviation of the final metrics of each model.
- ``estimator_rmse.png``, ``estimator_spearman.png``, ...: The metrics over the negotiation time.
- ``*_until_median_round.png``: The same plots until the median session length, so that at least half of the
  sessions contribute to each point.

``EstimatorMetricLogger`` evaluates every model at every offer, which may be slow for large domains. If you need
only the final estimations, use ``EstimatorOnlyFinalMetricLogger``.

.. tip::

   If you already have a finished tournament, you can evaluate a new model on it without running the agents again:
   ``python run.py <config> --replay --estimators my_opponent_model.MyFrequencyOpponentModel``. See
   :doc:`log_analysis`.

Tips
----

- Keep the model independent of the opponent's real preferences: it receives only the agent's own preference
  (for the domain information) and the offers.
- If the model uses randomness (e.g., sampling or a machine learning model), seed it from ``random`` or
  ``numpy.random``, which the tournament seeds for each session, e.g., ``random.Random(random.getrandbits(64))``.
- The estimated utilities of a uniform estimation are all equal, so the correlations are 0 until the model learns.
- Testing baselines: ``EstimatedPreference(reference, "Opposite")`` assumes the opposite of the agent's preferences,
  and ``EstimatedPreference(opponent_preference, "Same")`` gives a perfect estimation.
- The built-in models in ``opponent_models/`` are good examples, e.g., ``CUHKOpponentModel`` (simple) and
  ``BayesianOpponentModel`` (advanced).

Next: :doc:`logger`.
