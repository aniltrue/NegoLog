Learning Across Sessions
========================

In a **repeated negotiation**, an agent meets the same opponents several times. In this tutorial, you extend the
time-based agent of :doc:`first_agent` so that it remembers how each opponent behaved and adapts its strategy in the
next sessions.

How it works
------------

Enable ``learning`` in the tournament configuration (see :ref:`learning-across-sessions`). Then:

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - Member
     - With ``learning: true``
   * - ``initiate(opponent_name)``
     - ``opponent_name`` is the name of the opponent (otherwise ``None``). Load what you learned here.
   * - ``terminate(is_accepted, opponent_name, t)``
     - Called at the end of each session with the opponent name. Save what you learned here.
   * - ``self.storage_dir``
     - The directory of your agent, i.e., ``agent_storage/<tournament name>/<agent name>/`` (otherwise ``None``).

The agent object is created again for each session, so the attributes are not kept: save the learned data as files in
``self.storage_dir``. The storage is cleaned when a new tournament starts, and kept for ``--continue`` and
``--replay``.

Step 1: Implement the agent
---------------------------

The agent learns the lowest target utility for each opponent: after an agreement, it concedes less to that opponent
in the next session; after a failure, it concedes more. Save the following as ``my_learning_agent.py`` in the
repository root:

.. code-block:: python

   import json
   import os
   from typing import Dict, Optional

   import nenv
   from nenv import Action


   class MyLearningAgent(nenv.AbstractAgent):
       """
           **My Learning Agent**:
               A time-based concession agent which learns its lowest target utility for each opponent across the
               sessions. It concedes less to an opponent after an agreement, and more after a failure.
       """
       e: float = 0.2                  #: Concession parameter: e < 1 for Boulware, e > 1 for Conceder
       step: float = 0.05              #: Change of the lowest target utility after each session
       min_utility: float              #: The lowest target utility in this session
       history: Dict[str, float]       #: The lowest target utility for each opponent

       @property
       def name(self) -> str:
           return "MyLearningAgent"

       @property
       def history_path(self) -> str:
           return os.path.join(self.storage_dir, "history.json")

       def initiate(self, opponent_name: Optional[str]):
           self.history = {}

           # Load what is learned in the previous sessions; storage_dir is None without learning
           if self.storage_dir is not None and os.path.isfile(self.history_path):
               with open(self.history_path, encoding="utf-8") as file:
                   self.history = json.load(file)

           # Start from 0.5 against a new opponent (or without learning)
           self.min_utility = max(self.preference.reservation_value, self.history.get(opponent_name, 0.5))

       def receive_offer(self, bid: nenv.Bid, t: float):
           pass

       def act(self, t: float) -> Action:
           target_utility = 1. - (1. - self.min_utility) * (t ** (1. / self.e))

           bid = self.preference.get_bid_at(target_utility)

           offer = self.make_offer(bid)  # The reservation bid instead of a bid below the reservation value

           if self.can_accept() and self.last_received_bids[-1].utility >= offer.bid.utility:
               return self.accept_action

           return offer

       def terminate(self, is_accepted: bool, opponent_name: Optional[str], t: float):
           if self.storage_dir is None:  # Learning is disabled
               return

           # Concede less after an agreement, more after a failure
           if is_accepted:
               self.history[opponent_name] = min(0.95, self.min_utility + self.step)
           else:
               self.history[opponent_name] = max(self.preference.reservation_value, self.min_utility - self.step)

           with open(self.history_path, "w", encoding="utf-8") as file:
               json.dump(self.history, file, indent=2)

Without ``learning``, ``opponent_name`` and ``self.storage_dir`` are ``None``, and the agent behaves like
``MyAgent`` of :doc:`first_agent`. Handle both cases, so your agent also runs in the tournaments without learning.

Step 2: Run a repeated tournament
---------------------------------

Save the following configuration as ``tournament_configurations/my_learning_agent.yaml``:

.. code-block:: yaml

   agents:
     - my_learning_agent.MyLearningAgent
     - BoulwareAgent
     - HardHeaded
   domains: ["NoNoise_S_OppMed_BalZero_2"]
   deadline_round: 100
   repeat: 5               # Each pair negotiates five times in a row
   learning: true          # Opponent names and storage directories
   loggers:
     - BidSpaceLogger
     - TournamentSummaryLogger
   result_dir: results/my_learning_agent
   seed: 42

and run it:

.. code-block:: console

   python run.py tournament_configurations/my_learning_agent.yaml

The repetitions of a pair run one after another (unless ``shuffle`` is ``true``), so the agent adapts its strategy
in each repetition. The learned data is in ``agent_storage/my_learning_agent/MyLearningAgent/history.json``, e.g.:

.. code-block:: json

   {
     "Boulware": 0.95,
     "HardHeaded": 0.6
   }

Step 3: Compare the repetitions
-------------------------------

The session log file names end with the repetition (e.g., ``_repeat3``), so you can follow the utility of the agent
over the repetitions:

.. code-block:: python

   from nenv.utils import LogTable

   results = LogTable.load("results/my_learning_agent/results.csv", "CSV").to_data_frame("TournamentResults")
   results = results[results["AgentA"] == "MyLearningAgent"].copy()

   results["Repetition"] = results["FilePath"].str.extract(r"_repeat(\d+)")[0].fillna("1").astype(int)

   print(results.sort_values(["AgentB", "Repetition"])[["AgentB", "Repetition", "Result", "AgentAUtility"]])

Tips
----

- The storage is shared by all sessions of your agent, including both sides of a self-negotiation. Keep the data of
  each opponent separately (e.g., a key or a file for each opponent name).
- With ``n_worker`` other than 1, the sessions of your agent run at the same time. Use ``n_worker: 1`` for a repeated
  negotiation, unless your agent handles the concurrent access to its files.
- Keep the files small and save them in ``terminate``: the time spent in ``initiate`` and ``terminate`` does not count
  for the deadline, but each process has a time-out.
- An opponent model can be used for learning, too: e.g., save the estimated weights of the opponent in
  ``terminate``, and start the next session from them.
- If your agent trains a model from scratch or updates it during the tournament (e.g., scikit-learn, PyTorch,
  TensorFlow / Keras), seed the model from the seeded generators in ``initiate``, e.g.,
  ``seed = random.getrandbits(32)`` and ``MLPRegressor(..., random_state=seed)`` or ``torch.manual_seed(seed)``.
  Otherwise, a seeded tournament cannot be reproduced. A pre-trained model that is only loaded for inference does
  not need a seed.

Next: :doc:`opponent_model`.
