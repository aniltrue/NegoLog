import json
import os
import random
from typing import Dict, List, Optional, Tuple

import nenv
from nenv import Action, Bid


class QLearningAgent(nenv.AbstractAgent):
    """
        **Q-Learning Agent (example)**:
            A minimal reinforcement learning agent in the spirit of RLBOA [Bakker2019]_: the state is compressed into
            (time bucket, best received utility bucket), and the action is a target utility level. It offers the bid
            closest to the target utility, and accepts an offer which is at least as good as the target utility
            (AC_Next). The Q-table is read from a JSON file; the experiences are collected by *ExperienceLogger*,
            which also fits the Q-table at the end of the tournament.

        .. [Bakker2019] Jasper Bakker, Aron Hammond, Daan Bloembergen, and Tim Baarslag. 2019. RLBOA: A Modular Reinforcement Learning Framework for Autonomous Negotiating Agents. In Proceedings of AAMAS 2019, 260–268.
    """
    ACTIONS: List[float] = [1., .95, .9, .85, .8, .75, .7, .6, .5]    #: Target utility levels
    TIME_BUCKETS: int = 10                                          #: Number of time buckets in the state
    UTILITY_BUCKETS: int = 5                                        #: Number of received utility buckets in the state

    q_table: Dict[str, Dict[str, List[float]]]      #: Q-values ("q") and visit counts ("n") of each state
    epsilon: float                                  #: Exploration rate, 0 for evaluation
    trajectory: List[Tuple[str, int]]               #: Visited (state, action) pairs, read by ExperienceLogger
    best_received_utility: float                    #: The best utility received so far

    @property
    def name(self) -> str:
        return "QLearningAgent"

    @staticmethod
    def q_table_path() -> str:
        return os.environ.get("NEGOLOG_Q_TABLE", "results/rlboa_demo/q_table.json")

    def initiate(self, opponent_name: Optional[str]):
        self.q_table = {}
        self.epsilon = float(os.environ.get("NEGOLOG_Q_EPSILON", "0"))
        self.trajectory = []
        self.best_received_utility = 0.

        if os.path.isfile(self.q_table_path()):
            with open(self.q_table_path(), encoding="utf-8") as file:
                self.q_table = json.load(file)

    def receive_offer(self, bid: Bid, t: float):
        self.best_received_utility = max(self.best_received_utility, bid.utility)

    def state(self, t: float) -> str:
        time_bucket = min(int(t * self.TIME_BUCKETS), self.TIME_BUCKETS - 1)
        utility_bucket = min(int(self.best_received_utility * self.UTILITY_BUCKETS), self.UTILITY_BUCKETS - 1)

        return f"{time_bucket}_{utility_bucket}"

    def select_action(self, state: str) -> int:
        entry = self.q_table.get(state)

        if entry is None or random.random() < self.epsilon:
            return random.randrange(len(self.ACTIONS))

        tried = [action for action in range(len(self.ACTIONS)) if entry["n"][action] > 0]

        return max(tried, key=lambda action: entry["q"][action])  # Greedy among the tried actions

    def act(self, t: float) -> Action:
        state = self.state(t)
        action = self.select_action(state)

        self.trajectory.append((state, action))

        target_utility = max(self.preference.reservation_value, self.ACTIONS[action])

        if self.can_accept() and self.last_received_bids[-1].utility >= target_utility:
            return self.accept_action

        return self.make_offer(self.preference.get_bid_at(target_utility))
