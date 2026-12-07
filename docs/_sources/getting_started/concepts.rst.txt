Core Concepts
=============

This page introduces the terms used throughout NegoLog. If you are familiar with automated negotiation (e.g., Genius
or ANAC), you can skim it.

Domain, issues and bids
-----------------------

A **negotiation domain** consists of **issues** (e.g., *delivery time*, *price*), and each issue has discrete
**values** (e.g., *1 week*, *2 weeks*). A **bid** (i.e., an offer) assigns one value to each issue. All possible bids
form the **bid space**; its size is the product of the numbers of values of the issues.

.. code-block:: python

   from nenv import domain_loader

   # Both profiles of domains/NoNoise/Small/domainNoNoise_S_OppMed_BalZero_2
   preference_a, preference_b = domain_loader("NoNoise_S_OppMed_BalZero_2")

   print(preference_a.issues)          # [IssueA, IssueB, IssueC]
   print(len(preference_a.bids))       # 252 possible bids

Preferences and utility
-----------------------

Each agent has a private **preference profile** (:class:`~nenv.Preference.Preference`) represented by an *additive
utility function*. Each issue has a weight (the issue weights sum to 1), and each value of an issue has a value
weight in [0, 1]. The **utility** of a bid is the weighted sum of its value weights:

.. math::

   U(b) = \sum_{i} w_i \cdot v_i(b_i)

A domain may also have a **reservation bid**: the outcome if the negotiation ends without an agreement, as if it was
accepted. Both profiles have the same reservation bid, and the **reservation value** of an agent is its utility of the
reservation bid. Without a reservation bid, the reservation value is 0.

.. code-block:: python

   bid = preference_a.bids[0]                     # The bids are sorted by utility in descending order
   print(bid, preference_a.get_utility(bid))
   print(preference_a.reservation_bid)            # None if the domain has no reservation bid
   print(preference_a.reservation_value)          # Utility of the reservation bid, or 0
   print(preference_a.get_bid_at(0.7))            # The bid whose utility is closest to 0.7

Protocol: stacked alternating offers
------------------------------------

A **session** (i.e., a negotiation) is conducted between two agents, *AgentA* and *AgentB*, with the *stacked
alternating offers protocol*:

#. AgentA makes the first offer.
#. AgentB either accepts this offer or makes a counter-offer.
#. AgentA either accepts the counter-offer or makes a new one, and so on.

The negotiation ends with an **agreement** when an agent accepts the last received offer, or **fails** at the
**deadline**. A deadline is given in rounds (``deadline_round``), in seconds (``deadline_time``), or both; the
session ends when either limit is reached. Agents always observe the **normalized time** ``t`` in [0, 1], so the same
strategy works for both deadline types.

Agents know only their own preferences. They try to learn the opponent's preferences from the received offers.

Agents
------

An **agent** (:class:`~nenv.Agent.AbstractAgent`) decides what to offer and when to accept. Following the BOA
architecture [#boa]_, an agent consists of three components:

- **Bidding strategy**: What to offer.
- **Acceptance strategy**: When to accept the opponent's offer.
- **Opponent model**: Estimation of the opponent's preferences.

In a **repeated negotiation** (``learning: true``), an agent also gets the name of its opponent and a storage
directory to learn across the sessions. See :ref:`learning-across-sessions`.

See :doc:`../tutorials/first_agent` to develop an agent.

Opponent models
---------------

An **opponent model** (:class:`~nenv.OpponentModel.AbstractOpponentModel`) estimates the
preferences of the opponent from the received offers, as an :class:`~nenv.EstimatedPreference.EstimatedPreference`.

In NegoLog, the opponent models are **separated from the agent strategies**: The opponent models listed in the
tournament configuration (``estimators``) observe the received offers of each agent during the negotiation, and the
loggers compare their estimations with the real preferences of the opponent. Therefore, an opponent model can be
evaluated without being used in a strategy, and under different opponents. An agent can still use an opponent model
in its own strategy (see :doc:`../tutorials/agent_with_opponent_model`).

Loggers
-------

A **logger** (:class:`~nenv.logger.AbstractLogger.AbstractLogger`) is an analysis module called back during the
tournament: on each offer, at the end of each session and at the end of the tournament. Loggers write their columns
into the session and tournament logs, and generate summaries and graphs. See :doc:`../tutorials/logger`.

Bid space analysis
------------------

:class:`~nenv.BidSpace.BidSpace` represents all bids as points of the utilities of both agents. It provides the
well-known outcome measures:

- **Pareto frontier**: The bids that cannot be improved for one agent without making the other worse off.
- **Nash point**: The bid that maximizes the product of the utilities.
- **Kalai point**: The Pareto-optimal bid with the smallest difference between the utilities, as in Genius.
- **Opposition**: How competitive the domain is, i.e., the distance of the Kalai point to the ideal point (1, 1).
- **Balance score**: Which side the bid space favors, i.e., the mean difference between the :math:`r`-th highest
  utilities of the agents, :math:`\frac{1}{N} \sum_{r=1}^{N} (u_A^{(r)} - u_B^{(r)})` (equal to the difference of
  their mean utilities over all bids). A positive score favors AgentA, a negative one AgentB: after conceding the same
  number of bids, the favored agent still has a higher utility. Both measures ignore the reservation values.

.. code-block:: python

   from nenv import BidSpace

   bid_space = BidSpace(preference_a, preference_b)

   print(bid_space.nash_point, bid_space.kalai_point)
   print(len(bid_space.pareto), bid_space.calculate_opposition())

Tournaments
-----------

A **tournament** (:class:`~nenv.Tournament.Tournament`) runs the sessions for the configured agents, domains and
repetitions. The **pairing scheme** decides which agents negotiate with each other: by default (``RoundRobin``), each
agent negotiates with each other agent in each domain, on both sides. See :doc:`../user_guide/configuration`.

.. [#boa] Tim Baarslag, Koen Hindriks, Mark Hendrikx, Alexander Dirkzwager, and Catholijn Jonker. 2014. Decoupling
   Negotiating Agents to Explore the Space of Negotiation Strategies. Springer Japan, Tokyo, 61–83.
   https://doi.org/10.1007/978-4-431-54758-7_4
