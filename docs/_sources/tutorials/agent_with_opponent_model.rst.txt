Using an Opponent Model in an Agent
===================================

The agent in :doc:`first_agent` offers the closest bid to its target utility, regardless of the opponent. However,
there are usually many bids with almost the same utility for the agent but different utilities for the opponent.
In this tutorial, the agent learns the opponent's preferences and selects the best bid for the opponent among the
bids around its target utility. This is a common way to reach better (i.e., closer to the Pareto frontier) agreements.

Estimators vs. the agent's own model
------------------------------------

There are two ways for an opponent model to observe the negotiation:

- **Configured estimators** (``estimators`` in the configuration) observe the received offers of **all** agents, so
  the loggers can evaluate them. They are accessible via ``self.estimators``, but their list depends on the
  configuration. Do not update them yourself; the framework updates them before calling ``receive_offer``.
- **The agent's own model** is part of the strategy. The agent creates it in ``initiate`` and updates it in
  ``receive_offer``. Use this for your strategy, so that it does not depend on the configuration.

The agent
---------

Save the following as ``my_om_agent.py``:

.. code-block:: python

   from typing import Optional

   import nenv
   from nenv import Action, Bid
   from opponent_models import ClassicFrequencyOpponentModel


   class MyOMAgent(nenv.AbstractAgent):
       """
           **My Opponent-Aware Agent**:
               A time-based concession agent which offers the best bid for the opponent (according to its opponent
               model) among the bids around its target utility.
       """
       e: float = 0.2                                          #: Concession parameter
       window: float = 0.05                                    #: Width of the utility window for the bid selection
       min_utility: float                                      #: The lowest target utility
       opponent_model: ClassicFrequencyOpponentModel           #: Opponent model of the agent

       @property
       def name(self) -> str:
           return "MyOMAgent"

       def initiate(self, opponent_name: Optional[str]):
           self.min_utility = max(self.preference.reservation_value, 0.5)
           self.opponent_model = ClassicFrequencyOpponentModel(self.preference)

       def receive_offer(self, bid: Bid, t: float):
           self.opponent_model.update(bid, t)

       def act(self, t: float) -> Action:
           target_utility = 1. - (1. - self.min_utility) * (t ** (1. / self.e))

           # Candidate bids around the target utility
           candidates = self.preference.get_bids_at_range(target_utility, target_utility + self.window)

           if len(candidates) == 0:
               candidates = [self.preference.get_bid_at(target_utility)]

           # The best candidate for the opponent according to the estimated preferences
           estimated_preference = self.opponent_model.preference
           bid = max(candidates, key=lambda candidate: estimated_preference.get_utility(candidate))

           offer = self.make_offer(bid)  # The reservation bid instead of a bid below the reservation value

           if self.can_accept() and self.last_received_bids[-1].utility >= offer.bid.utility:
               return self.accept_action

           return offer

The opponent model is constructed with the agent's own preference, which only provides the domain information
(issues and values). Its ``preference`` property returns the estimated preferences of the opponent as an
:class:`~nenv.EstimatedPreference.EstimatedPreference`, which has the same methods as a ``Preference`` (e.g.,
``get_utility``).

Compare both agents
-------------------

Add both agents to a configuration (``tournament_configurations/my_om_agent.yaml``). ``my_agent.MyAgent`` is the agent
of :doc:`first_agent`, so ``my_agent.py`` must also be in the working directory:

.. code-block:: yaml

   agents:
     - my_om_agent.MyOMAgent
     - my_agent.MyAgent
     - BoulwareAgent
     - ConcederAgent
     - HardHeaded
   domains: ["NoNoise_S_OppMed_BalZero_2", "S_OppMed_BalMed_1"]
   deadline_round: 100
   loggers:
     - BidSpaceLogger
     - TournamentSummaryLogger
   result_dir: results/my_om_agent
   seed: 42

.. code-block:: console

   python run.py tournament_configurations/my_om_agent.yaml

In ``summary.xlsx``, compare ``Avg.Utility``, ``Avg.OpponentUtility`` and ``Avg.NashDistance`` of ``MyOMAgent`` and
``MyAgent``. Both agents follow the same concession curve, so the differences show the effect of the opponent-aware
bid selection. The small domains in this example leave little room for it; try larger domains (e.g.,
``"M_OppMed_BalZero_1"``) with more issues and values.

Experiment
----------

- Replace ``ClassicFrequencyOpponentModel`` with another built-in model (see :doc:`../user_guide/components`),
  e.g., ``BayesianOpponentModel`` or ``ConflictBasedOpponentModel``.
- Use your own model from :doc:`opponent_model`.
- Change ``window``: a wider window gives more freedom to the opponent model, but may concede more.

Next: :doc:`learning_agent`.
