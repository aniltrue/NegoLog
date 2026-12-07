from typing import Optional

import numpy as np

import nenv
from nenv import Action, Bid
from opponent_models import ConflictBasedOpponentModel
from agents.HybridAgent.HybridAgent import HybridAgent


class CBOMAgent(HybridAgent):
    """
        **CBOM Agent by Mehmet Onur Keskin**:
            CBOM Agent incorporates the Conflict-Based Opponent Model (CBOM) into the Hybrid strategy (Algorithm 2). In
            each round, it calculates the target utility of the Hybrid strategy, and collects the candidate bids in the
            window :math:`[TU - \\epsilon, TU + \\epsilon]` which it has not offered before. The window is enlarged by 0.01
            until a candidate is found. Until *n* offers are received, it selects the candidate with the maximum utility;
            then, the candidate maximizing the product of its utility and the estimated opponent utility. It accepts the
            received offer if its utility is at least the minimum utility of its offers including the candidate.
            [Keskin2023]_ [Keskin2021]_

        The paper gives :math:`P_0 = 0.9`, :math:`P_1 = 0.7` and :math:`P_2 = 0.4`. :math:`P_3 = 0.5` is taken from the
        Hybrid strategy [Keskin2021]_. *n = 3* and the initial :math:`\\epsilon = 0.02` are not specified in the paper
        (default values). The bids below the reservation value are not offered.

        *Note*: When all bids have been offered, the previously offered bids can be offered again, since the sessions in
        NegoLog cannot be ended without an agreement before the deadline.

        .. [Keskin2023] Mehmet Onur Keskin, Berk Buzcu, and Reyhan Aydoğan. Conflict-based negotiation strategy for human-agent negotiation. Applied Intelligence, 53(24):29741–29757, dec 2023. <https://doi.org/10.1007/s10489-023-05001-9>
        .. [Keskin2021] Mehmet Onur Keskin, Umut Çakan, and Reyhan Aydoğan. 2021. Solver Agent: Towards Emotional and Opponent-Aware Agent for Human-Robot Negotiation. In Proceedings of the 20th International Conference on Autonomous Agents and MultiAgent Systems (AAMAS '21). International Foundation for Autonomous Agents and Multiagent Systems, Richland, SC, 1557–1559.
    """

    n: int = 3                                          #: Minimum number of received offers to use the opponent model
    epsilon: float = 0.02                               #: Initial window size
    opponent_model: ConflictBasedOpponentModel          #: Conflict-Based Opponent Model
    utilities: np.ndarray                               #: Utilities of all bids (in the order of the bids)
    eligible: np.ndarray                                #: Whether the bid is above the reservation value
    offered: np.ndarray                                 #: Whether the bid has been offered by the agent

    @property
    def name(self) -> str:
        return "CBOM"

    def initiate(self, opponent_name: Optional[str]):
        self.p0 = 0.9
        self.p1 = 0.7
        self.p2 = max(0.4, self.preference.reservation_value)
        self.p3 = 0.5

        self.my_last_bids = []

        self.utilities = np.array([bid.utility for bid in self.preference.bids])
        self.eligible = self.utilities >= self.preference.reservation_value
        self.offered = np.zeros(len(self.utilities), dtype=bool)

        self.opponent_model = ConflictBasedOpponentModel(self.preference)

    def receive_offer(self, bid: Bid, t: float):
        self.opponent_model.update(bid, t)

    def act(self, t: float) -> Action:
        # Target utility of the Hybrid strategy
        target_utility = self.time_based(t)

        if len(self.last_received_bids) > 2:
            target_utility = (1. - t * t) * self.behaviour_based(t) + t * t * target_utility

        target_utility = max(target_utility, self.preference.reservation_value)

        # Candidate bids (Lines 1-9)
        candidates = self.get_candidates(target_utility)

        # Select the bid (Lines 10-15): maximum utility, or maximum product with the estimated opponent utility
        scores = self.utilities[candidates]

        if len(self.last_received_bids) >= self.n:
            scores = scores * (self.preference.vectorized_bids[candidates] @ self.opponent_model.preference.weight_vector)

        index = candidates[int(np.argmax(scores))]
        bid = self.preference.bids[index]

        # Acceptance (Lines 16-17)
        if self.can_accept() and                 min([my_bid.utility for my_bid in self.my_last_bids] + [bid.utility]) <= self.last_received_bids[-1].utility:
            return self.accept_action

        self.my_last_bids.append(bid)
        self.offered[index] = True

        return nenv.Offer(bid)

    def get_candidates(self, target_utility: float) -> np.ndarray:
        """
            The indices of the bids in the window around the target utility which are not offered before. The window is
            enlarged by 0.01 until a candidate is found.

            :param target_utility: Target utility
            :return: Indices of the candidate bids
        """
        available = self.eligible & ~self.offered

        if not available.any():  # All bids are offered
            available = self.eligible

        if not available.any():  # No bid above the reservation value
            return np.array([0])

        distances = np.abs(self.utilities - target_utility)
        nearest = distances[available].min()

        epsilon = self.epsilon

        while nearest > epsilon:
            epsilon += 0.01

        return np.flatnonzero(available & (distances <= epsilon))
