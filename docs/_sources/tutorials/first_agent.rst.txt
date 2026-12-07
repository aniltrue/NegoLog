Your First Agent
================

In this tutorial, you implement a **time-based concession agent**, run it against the built-in agents, and read its
results.

The agent interface
-------------------

Each agent extends :class:`~nenv.Agent.AbstractAgent` and implements four members:

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - Member
     - Description
   * - ``name`` (property)
     - A unique name of the agent, used in the logs.
   * - ``initiate(opponent_name)``
     - Called before each session. Initialize your variables here, **not in the constructor**. ``opponent_name`` is
       ``None`` unless ``learning`` is enabled (see :doc:`learning_agent`).
   * - ``receive_offer(bid, t)``
     - Called when an offer is received from the opponent, e.g., to update an opponent model.
   * - ``act(t)``
     - Called on the agent's turn. Returns an :class:`~nenv.Action.Offer` (bidding strategy) or an
       :class:`~nenv.Action.Accept` (acceptance strategy).

``terminate(is_accepted, opponent_name, t)`` is called at the end of each session and is optional. With ``learning``,
save what your agent learned into ``self.storage_dir`` here.

The agent also has some useful attributes:

- ``self.preference``: The agent's own :class:`~nenv.Preference.Preference`.
- ``self.last_received_bids``: The history of the received bids. Their ``utility`` is the agent's own utility.
- ``self.can_accept()``: Whether there is an offer to accept (i.e., the agent has received an offer).
- ``self.accept_action``: An ``Accept`` action for the last received offer.
- ``self.make_offer(bid)``: An ``Offer`` action for the bid, or for the reservation bid if the bid is worse than the
  reservation value.

``t`` is the **normalized time** in [0, 1], for both round-based and time-based deadlines.

Step 1: Implement the agent
---------------------------

Save the following as ``my_agent.py`` in the repository root:

.. code-block:: python

   from typing import Optional

   import nenv
   from nenv import Action, Bid


   class MyAgent(nenv.AbstractAgent):
       """
           **My Agent**:
               A time-based concession agent. It offers the bid closest to its target utility, and accepts the
               opponent's offer if it is at least as good as its next offer (i.e., AC_Next).
       """
       e: float = 0.2              #: Concession parameter: e < 1 for Boulware, e > 1 for Conceder
       min_utility: float          #: The lowest target utility

       @property
       def name(self) -> str:
           return "MyAgent"

       def initiate(self, opponent_name: Optional[str]):
           # Never offer a bid below the reservation value
           self.min_utility = max(self.preference.reservation_value, 0.5)

       def receive_offer(self, bid: Bid, t: float):
           pass  # This agent does not learn from the received offers

       def act(self, t: float) -> Action:
           # Bidding strategy: concede from 1 to the minimum utility over time
           target_utility = 1. - (1. - self.min_utility) * (t ** (1. / self.e))

           bid = self.preference.get_bid_at(target_utility)

           # Never offer a bid below the reservation value: make_offer offers the reservation bid instead
           offer = self.make_offer(bid)

           # Acceptance strategy (AC_Next): accept if the received offer is at least as good as my next offer
           if self.can_accept() and self.last_received_bids[-1].utility >= offer.bid.utility:
               return self.accept_action

           return offer

The **bidding strategy** calculates a target utility which decreases from 1 to ``min_utility`` over time. With
``e = 0.2``, the agent concedes slowly at the beginning and quickly near the deadline (Boulware-like).
:meth:`~nenv.Preference.Preference.get_bid_at` returns the bid whose utility is the closest to the target.
:meth:`~nenv.Agent.AbstractAgent.make_offer` creates the offer: it offers the reservation bid when the bid is worse
than the reservation value (the outcome without an agreement). It uses
:meth:`~nenv.Preference.Preference.get_utility`, so it also works for a bid that you create yourself (its ``utility``
is ``-1``). Without a reservation bid, it never replaces a bid. You can still return
``nenv.Offer(bid)`` directly.

There are two ways to keep the offers above the reservation value:

- **make_offer** (recommended): Return ``self.make_offer(bid)`` in ``act``. Create the offer before the acceptance
  check, so that the acceptance strategy compares the received offer with the bid that is actually offered.
- **reservation_floor**: Decorate ``act`` with :func:`~nenv.utils.Reservation.reservation_floor`, which applies
  ``make_offer`` to every offer that ``act`` returns. Use it for an existing strategy with many return paths (e.g., a
  re-implemented ANAC agent) which you do not want to change; the built-in agents use it to keep their original
  strategies. Its acceptance strategy does not know the replaced offer.

  .. code-block:: python

     from nenv.utils import reservation_floor

     @reservation_floor
     def act(self, t: float) -> Action:
         ...
         return nenv.Offer(bid)

The **acceptance strategy** accepts the opponent's last offer if it is at least as good as the bid the agent would
offer next. Always check ``self.can_accept()`` before accepting: the first agent cannot accept in the first round, and
an invalid action ends the session with an ``Error``.

Step 2: Run a tournament
------------------------

Save the following configuration as ``tournament_configurations/my_agent.yaml``:

.. code-block:: yaml

   agents:
     - my_agent.MyAgent        # Your agent by its import path
     - BoulwareAgent
     - ConcederAgent
     - HardHeaded
   domains: ["NoNoise_S_OppMed_BalZero_2", "S_OppMed_BalMed_1"]
   deadline_round: 100
   loggers:
     - BidSpaceLogger
     - TournamentSummaryLogger
   result_dir: results/my_agent
   seed: 42

and run it:

.. code-block:: console

   python run.py tournament_configurations/my_agent.yaml

The tournament runs 24 sessions (4 agents, each pair on both sides, 2 domains).

Step 3: Read the results
------------------------

``results/my_agent/summary.xlsx`` compares the agents. For example:

.. code-block:: python

   import pandas as pd

   summary = pd.read_excel("results/my_agent/summary.xlsx", sheet_name="Summary")
   print(summary[["AgentName", "Avg.Utility", "Avg.OpponentUtility", "Avg.NashDistance", "AgreementRate"]])

``Avg.Utility`` is the average utility the agent obtained, ``Avg.NashDistance`` shows how close the outcomes are to
the Nash point (i.e., how fair and efficient), and ``AgreementRate`` is the ratio of the sessions with an agreement.
The session logs in ``results/my_agent/sessions/`` show each offer of your agent.

Experiment
----------

- Change ``e`` to ``1.`` (linear) or ``2.`` (Conceder-like), and compare the utilities and the acceptance rates.
- Use ``deadline_time: 10`` and ``deadline_round: null`` to see the behavior under a time-based deadline.
- Try the AC_Const acceptance strategy: accept if the received utility is above a constant (e.g., ``0.8``).

Tips
----

- Use the ``Preference`` helpers for the bid selection: ``get_bid_at(utility)``,
  ``get_bids_at_range(lower, upper)``, ``get_random_bid(lower, upper)``, ``bids`` (sorted in descending order of
  utility), ``max_util_bid`` and ``min_util_bid``.
- Fixed parameters can be class attributes (like ``e``); session-specific variables are initialized in ``initiate``.
- For randomness, use ``random`` or ``numpy.random``: with ``seed``, the tournament seeds them before each session,
  so the results can be reproduced. If your agent needs its own generator, take its seed from them, e.g.,
  ``self.rng = random.Random(random.getrandbits(64))``, as the built-in agents do. ``random.Random()`` without a
  seed is seeded by the operating system, so your agent would behave differently in each run. A constant seed (e.g.,
  ``random.Random(42)``) is also reproducible, but then the agent draws the same numbers in every session.
- The agent objects are created for each session, but do not rely on the constructor: it is called by the framework
  with a fixed signature.
- The bundled agents in ``agents/`` are good examples, e.g., ``agents/boulware/Boulware.py``.

Next, use an opponent model in your strategy: :doc:`agent_with_opponent_model`.
