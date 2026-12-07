import json
import os
import random
from statistics import mean
from typing import Dict, List, Optional, Tuple

import nenv
from nenv import Action, Bid
from opponent_models import ANLFrequencyOpponentModel
from nenv.utils import reservation_floor


class ChargingBoul(nenv.AbstractAgent):
    """
        **ChargingBoul by Joe Shymanski**:
            ChargingBoul is a Boulware agent with an increasing randomness. Its utility goal is
            :math:`g(t) = m + (1 - m)(1 - t^{1/E})`, and it offers a random bid in the window
            :math:`[g(t) - (3t + 1)\\epsilon, g(t) + (3t + 1)\\epsilon]` where :math:`\\epsilon` is the granularity of
            the bid space. If the selected bid is not better than the best bid received so far, it re-proposes the best
            received bid. It accepts the received offer if it is at least as good as the bid it would offer. With
            learning, it adapts its strategy to the opponent's strategy learned in the previous negotiations.
            [Shymanski2025]_

        ANAC 2022 (ANL) individual utility runner-up.

        **Learning**: At the end of a negotiation, ChargingBoul calculates the *Unique Bid Index* (UBI, when the
        opponent begins to offer new bids) and the *Average Utility Index* (AUI, how much the opponent concedes) from
        the received offers, and saves them into a file for each opponent (i.e., *<storage_dir>/<opponent name>.json*).
        In the *next* negotiation with the same opponent, the opponent is classified as:

        - **Boulwarish** if :math:`UBI \\geq 5`: :math:`E = 0.2 \\cdot 2^{5 - UBI}`. When
          :math:`t > 1 - 0.5^{\\min(UBI, 10)}`, it lowers *m* to 0.3, and re-proposes the best received bid if its
          utility is higher than *m* and its estimated utility for the opponent is lower than *2m*.
        - **Hardliner** if :math:`AUI \\leq 2`: The default strategy.
        - **Conceder** otherwise: :math:`m = 0.4`.

        Without learning (or in the first negotiation with an opponent), the default strategy is used (*m = 0.5*,
        *E = 0.1*). The opponent's utility is estimated by the frequency model of the ANL template agent.

        *Note*: In the competition code, the learned data was never loaded (the opponent was not known when the data was
        read), and the opponent model was given the utility instead of the best received bid; the strategy of the paper is
        implemented. ChargingBoul also ranked first when the agents were stripped of their learning mechanisms
        [Shymanski2025]_.

        .. [Shymanski2025] Joe Shymanski. ChargingBoul: A Competitive Negotiating Agent with Novel Opponent Modeling. arXiv preprint arXiv:2512.06595, 2025. <https://arxiv.org/abs/2512.06595>
    """

    e: float                                #: Concession parameter (E), 0.1 by default
    min_util: float                         #: Minimum utility goal (m), 0.5 by default
    max_util: float = 1.                    #: Maximum utility goal
    opponent_model: ANLFrequencyOpponentModel   #: Frequency-based opponent model of the ANL template agent
    opponent_strategy: Optional[str]        #: Learned strategy of the opponent, None without learned data
    summary: Optional[Dict[str, int]]       #: Learned UBI and AUI of the opponent, None without learned data
    file_path: Optional[str]                #: File of the opponent in the storage, None without learning
    tolerance: float                        #: Granularity of the bid space
    received_bids: List[Bid]                #: Received bids which are not re-proposed yet
    received_utils: List[float]             #: Utilities of the received bids
    best_received_bid: Optional[Bid]        #: Best received bid which is not re-proposed yet
    best_received_util: float               #: Utility of the best received bid

    @property
    def name(self) -> str:
        return "ChargingBoul"

    def initiate(self, opponent_name: Optional[str]):
        self.e = 0.1
        self.min_util = 0.5
        self.opponent_model = ANLFrequencyOpponentModel(self.preference)
        self.opponent_strategy = None
        self.summary = None
        self.file_path = None

        if self.storage_dir is not None and opponent_name is not None:  # Learning is enabled
            self.file_path = os.path.join(self.storage_dir, f"{opponent_name}.json")

            self.detect_strategy()

        self.received_bids = []
        self.received_utils = []
        self.best_received_bid = None
        self.best_received_util = 0.

        # The smallest difference between the best two weighted values of an issue
        self.tolerance = 1.

        for issue in self.preference.issues:
            if len(issue.values) > 1:
                values = sorted([self.preference.issue_weights[issue] * self.preference.value_weights[issue][value]
                                 for value in issue.values], reverse=True)

                self.tolerance = min(self.tolerance, values[0] - values[1])

    def receive_offer(self, bid: Bid, t: float):
        self.opponent_model.update(bid, t)

        # Keep the history of the received bids and the best alternative
        self.received_bids.append(bid)
        self.received_utils.append(bid.utility)

        if bid.utility > self.best_received_util:
            self.best_received_bid = bid
            self.best_received_util = bid.utility

    @reservation_floor
    def act(self, t: float) -> Action:
        if self.opponent_strategy == "boulware" and t > 1. - 0.5 ** min(self.summary["ubi"], 10):
            # If the Boulwarish opponent is not going to concede much more, try to make a reasonable concession
            bid = self.make_concession(t)
        else:
            bid = self.make_bid(t)

        # Re-propose the best received bid, if it is better than the generated bid
        if self.best_received_util >= self.preference.get_utility(bid) and len(self.received_bids) > 1:
            i = self.received_utils.index(self.best_received_util)
            bid = self.received_bids.pop(i)
            self.received_utils.pop(i)

            # Find the next best
            self.best_received_util = max(self.received_utils)
            i = self.received_utils.index(self.best_received_util)
            self.best_received_bid = self.received_bids[i]

        # Accept if the received offer is at least as good as the bid to offer
        if self.can_accept() and self.last_received_bids[-1].utility >= self.preference.get_utility(bid):
            return self.accept_action

        return nenv.Offer(bid)

    def terminate(self, is_accepted: bool, opponent_name: Optional[str], t: float):
        if self.file_path is None:  # Learning is disabled
            return

        ubi, aui = self.summarize_opponent()

        with open(self.file_path, "w") as f:
            json.dump({"ubi": ubi, "aui": aui}, f)

    def detect_strategy(self):
        """
            Classify the opponent based on the learned UBI and AUI, and adapt the parameters.

            :return: Nothing
        """
        if not os.path.isfile(self.file_path):  # First negotiation with the opponent
            return

        with open(self.file_path, "r") as f:
            self.summary = json.load(f)

        if self.summary["ubi"] >= 5:
            self.opponent_strategy = "boulware"
            self.e = 0.2 * 2. ** (5 - self.summary["ubi"])
        elif self.summary["aui"] <= 2:
            self.opponent_strategy = "hardline"
        else:
            self.opponent_strategy = "concede"
            self.min_util = 0.4

    def summarize_opponent(self) -> Tuple[int, int]:
        """
            Calculate the Unique Bid Index (UBI) and the Average Utility Index (AUI) of the opponent. The received bids
            are halved while the right half has more unique bids (UBI) or a higher average utility (AUI).

            :return: UBI and AUI
        """
        # Detect how much the number of unique bids is increasing
        unique_bid_index = 0
        s = round(len(self.received_bids) / 2)
        left = self.received_bids[:s]
        right = self.received_bids[s:]

        while len(set(left)) > 0 and len(set(right)) > 0 and len(set(left)) < len(set(right)):
            unique_bid_index += 1
            s = round(len(right) / 2)
            left = right[:s]
            right = right[s:]

        # Detect how much the average utility is increasing
        avg_utility_index = 0
        s = round(len(self.received_utils) / 2)
        left = self.received_utils[:s]
        right = self.received_utils[s:]

        while len(set(left)) > 0 and len(set(right)) > 0 and mean(left) < mean(right):
            avg_utility_index += 1
            s = round(len(right) / 2)
            left = right[:s]
            right = right[s:]

        return unique_bid_index, avg_utility_index

    def make_concession(self, t: float) -> Bid:
        """
            Re-propose the best received bid against a Boulwarish opponent, if it is acceptable for both sides.

            :param t: Current negotiation time
            :return: Selected bid
        """
        self.min_util = 0.3

        if self.best_received_bid is None:
            return self.make_bid(t)

        opponent_util = self.opponent_model.preference.get_utility(self.best_received_bid)

        if self.best_received_util > self.min_util and opponent_util < 2. * self.min_util:
            return self.best_received_bid

        return self.make_bid(t)

    def make_bid(self, t: float) -> Bid:
        """
            Select a random bid around the utility goal.

            :param t: Current negotiation time
            :return: Selected bid
        """
        options = self.get_bids(self.get_utility_goal(t), t)

        # If we cannot find a good bid, get the maximum utility bid
        if len(options) == 0:
            options = self.get_bids(self.max_util, t)

        if len(options) == 0:  # No bid in the window of the maximum utility due to the floating-point utilities
            options = [self.preference.bids[0]]

        return random.choice(options)

    def get_utility_goal(self, t: float) -> float:
        """
            Boulware utility goal: :math:`g(t) = m + (1 - m)(1 - t^{1/E})`

            :param t: Current negotiation time
            :return: Utility goal
        """
        ft1 = 1.

        if self.e != 0:
            ft1 = round(1. - t ** (1. / self.e), 6)

        return max(min(self.min_util + (self.max_util - self.min_util) * ft1, self.max_util), self.min_util)

    def get_bids(self, utility_goal: float, t: float) -> List[Bid]:
        """
            The bids in the window around the utility goal. The window widens over time.

            :param utility_goal: Utility goal
            :param t: Current negotiation time
            :return: List of bids in the window
        """
        lower_bound = utility_goal - (t * 3 + 1) * self.tolerance
        upper_bound = utility_goal + (t * 3 + 1) * self.tolerance

        return [bid for bid in self.preference.get_bids_at_range(lower_bound, upper_bound)
                if lower_bound <= bid.utility <= upper_bound]
