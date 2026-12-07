import json
import math
import os
import random
from typing import Dict, List, Optional
import numpy as np
import nenv
from nenv import Action, Bid
from opponent_models import GeniusWebFrequencyOpponentModel
from nenv.utils import reservation_floor


class LuckyAgent2022(nenv.AbstractAgent):
    """
        **LuckyAgent2022 by Arash Ebrahimnezhad**:
            LuckyAgent2022 has BOA components and its learning methods over negotiation sessions. To improve its utility
            over sessions, it proposes SLM, a LSN Stop-Learning mechanism, to prevent overfitting by adapting it to a
            multi-armed bandit problem. It finds the best value for variables of a time-dependent bidding strategy for
            the opponent. [Ebrahimnezhad2022]_

        ANAC 2022 (ANL) participant.

        **Learning**: At the end of a negotiation, LuckyAgent2022 saves the agreement utility (0 without an agreement)
        and the parameters of its bidding strategy (*min* and *e*) into the files of the opponent (i.e.,
        *<storage_dir>/m_data_<opponent name>* and *<storage_dir>/c_data_<opponent name>*). In the *next* negotiation
        with the same opponent, it keeps the parameters after a good agreement, concedes less after a poor agreement,
        and concedes more after a failure. The stop-learning mechanism keeps the last parameters with an increasing
        probability when the outcome has not changed. Without learning (or in the first negotiation with an opponent),
        the default parameters are used (*min = 0.6*, *e = 0.05*).

        .. [Ebrahimnezhad2022]  A. Ebrahimnezhad and F. Nassiri-Mofakham, LuckyAgent2022: A Stop-Learning Multi-Armed Bandit Automated Negotiating Agent. 2022 13th International Conference on Information and Knowledge Technology (IKT), Karaj, Iran, Islamic Republic of, 2022, pp. 1-6, doi: 10.1109/IKT57960.2022.10039035.
    """
    alpha: float
    betta: float
    NUMBER_OF_GOALS: int = 5
    agreement_utility: float
    who_accepted: Optional[str]
    is_called: bool

    max: float
    min: float
    e: float
    increasing_e: float
    decreasing_e: float
    epsilon: float
    good_agreement_u: float
    condition_d: float

    opponent_model: GeniusWebFrequencyOpponentModel
    tolerance: float                    #: Granularity of the bid space
    other: Optional[str]                #: Name of the opponent, None without learning
    last_offer: Optional[Bid]           #: The last offered bid
    accepted: bool                      #: Whether the agent accepted the opponent's offer

    @property
    def name(self) -> str:
        return "LuckyAgent2022"

    def initiate(self, opponent_name: Optional[str]):
        self.alpha = 1.0
        self.betta = 0.0
        self.agreement_utility = 0.0
        self.who_accepted = None
        self.is_called = False

        self.max = 1.0
        self.min = 0.6
        self.e = 0.05
        self.increasing_e = 0.025
        self.decreasing_e = 0.025
        self.epsilon = 1.0
        self.good_agreement_u = 0.95
        self.condition_d = 0

        self.opponent_model = GeniusWebFrequencyOpponentModel(self.preference)

        # The smallest difference between the best two weighted values of an issue
        self.tolerance = 1.

        for issue in self.preference.issues:
            if len(issue.values) > 1:
                values = sorted([self.preference.issue_weights[issue] * self.preference.value_weights[issue][value]
                                 for value in issue.values], reverse=True)
                self.tolerance = min(self.tolerance, values[0] - values[1])

        self.other = opponent_name if self.storage_dir is not None else None
        self.last_offer = None
        self.accepted = False

        # Set the parameters according to the saved data
        if self.other is not None:
            self.set_parameters(self.other)
            self.is_called = True

    def receive_offer(self, bid: Bid, t: float):
        self.opponent_model.update(bid, t)

    @reservation_floor
    def act(self, t: float) -> Action:
        self.cal_thresholds(t)

        if not self.can_accept():
            self.last_offer = self.preference.bids[0]

            return nenv.Offer(self.last_offer)

        next_bid = self.find_bid()
        # check if the last received offer is good enough
        if self.accept_condition(t, self.last_received_bids[-1], next_bid):
            # if so, accept the offer
            action = self.accept_action
            self.accepted = True
        else:
            # if not, find a bid to propose as counter offer
            action = nenv.Offer(next_bid)
            self.last_offer = next_bid
            # self.my_bids.append(next_bid)

        # send the action
        return action

    def accept_condition(self, t: float, received_bid: Bid, next_bid) -> bool:
        if received_bid is None or not self.can_accept():
            return False

        progress = t

        # set reservation value
        reservation = self.preference.reservation_value

        received_bid_utility = self.preference.get_utility(received_bid)
        condition1 = received_bid_utility >= self.threshold_acceptance and received_bid_utility >= reservation
        condition2 = progress > 0.97 and received_bid_utility > self.min and received_bid_utility >= reservation
        condition3 = self.alpha * float(received_bid_utility) + self.betta >= self.preference.get_utility(next_bid) and received_bid_utility >= reservation

        return condition1 or condition2 or condition3

    def cal_thresholds(self, t: float):
        progress = t
        self.threshold_high = self.p(self.min + 0.1, self.max, self.e, progress)
        self.threshold_acceptance = self.p(self.min + 0.1, self.max, self.e, progress) - (0.1 * (progress + 0.0000001))
        self.threshold_low = self.p(self.min + 0.1, self.max, self.e, progress) - (0.1 * (
                    progress + 0.0000001)) * abs(math.sin(progress * 60))

    def find_bid(self) -> Bid:
        """
        @return next possible bid with current target utility, or null if no such
                bid.
        """
        interval = self.threshold_high - self.threshold_low
        s = interval / self.NUMBER_OF_GOALS

        utility_goals = []
        for i in range(self.NUMBER_OF_GOALS):
            utility_goals.append(self.threshold_low + s * i)
        utility_goals.append(self.threshold_high)

        options = self.get_bids(random.choice(utility_goals))

        opponent_utilities = []
        for option in options:
            if self.opponent_model != None:
                opp_utility = float(
                    self.opponent_model.preference.get_utility(option))
                if opp_utility > 0:
                    opponent_utilities.append(opp_utility)
                else:
                    opponent_utilities.append(0.00001)
            else:
                opponent_utilities.append(0.00001)

        if len(options) == 0:
            # if we can't find good bid, get max util bid....
            options = self.get_bids(self.preference.bids[0].utility)

            if len(options) == 0:  # No bid in the window of the maximum utility due to the floating-point utilities
                options = [self.preference.bids[0]]

            return options[random.randint(0, len(options) - 1)]
        # pick a random one.

        next_bid = random.choices(list(options), weights=opponent_utilities)[0]

        for bid_detaile in self.last_received_bids:
            if self.preference.get_utility(bid_detaile) >= self.preference.get_utility(next_bid):
                next_bid = bid_detaile

        return random.choices(options, weights=opponent_utilities)[0]

    def get_bids(self, utility_goal: float) -> List[Bid]:
        """
            The bids in the window below the utility goal, as in the original implementation (*ExtendedUtilSpace*).

            :param utility_goal: Utility goal
            :return: List of bids in :math:`[goal - tolerance, goal]`
        """
        lower_bound = utility_goal - self.tolerance

        return [bid for bid in self.preference.get_bids_at_range(lower_bound, utility_goal)
                if lower_bound <= bid.utility <= utility_goal]

    def terminate(self, is_accepted: bool, opponent_name: Optional[str], t: float):
        if self.other is None:  # Learning is disabled
            return

        if is_accepted:  # Utility of the agreement
            agreement_bid = self.last_received_bids[-1] if self.accepted else self.last_offer
            self.agreement_utility = self.preference.get_utility(agreement_bid)

        self.save_data()

    def set_parameters(self, opp: str):
        """
            Set the parameters of the bidding strategy (*min* and *e*) according to the saved data of the opponent.

            :param opp: Name of the opponent
            :return: Nothing
        """
        if not os.path.exists(self.data_path("m_data")):
            self.min = 0.6
            self.e = 0.05

            return

        rand_num = random.random()
        saved_data = self.return_saved_data("m_data")
        condition_data = self.return_saved_data("c_data")

        if opp not in saved_data:
            self.min = 0.6
            self.e = 0.05

            return

        history = saved_data[opp]

        self.good_agreement_u = max(0.7, self.good_agreement_u - len(history) * 0.01)

        # Stop-learning: keep the last parameters with an increasing probability if the outcome has not changed
        if len(history) >= 2 and ((history[-2][0] == 0 and history[-1][0] > 0) or
                                  (history[-2][1] == history[-1][1] and history[-2][2] == history[-1][2])):
            self.condition_d = condition_data[opp] + history[-1][0]

            if 0. <= self.condition_d < 1.:
                self.condition_d = 1.

            self.epsilon = self.epsilon / self.condition_d

            if rand_num > self.epsilon:
                self.min = history[-1][1]
                self.e = history[-1][2]
            else:
                self.update_parameters(history, condition_data[opp])
        else:
            self.update_parameters(history, condition_data[opp])

    def update_parameters(self, history: List[list], condition: float):
        """
            Update the parameters based on the last outcome with the opponent: concede less after a poor agreement,
            concede more after a failure, and keep them after a good agreement.

            :param history: Saved (agreement utility, min, e) of the previous negotiations with the opponent
            :param condition: Saved stop-learning condition of the opponent
            :return: Nothing
        """
        last = history[-1]

        if 0 < last[0] < self.good_agreement_u:
            self.min = min(0.7, last[1] + self.increasing_e)
            self.e = max(0.005, last[2] - self.increasing_e)

        if last[0] == 0:
            self.condition_d = max(0., condition - (1. - self.ff(history, last[1])))
            self.min = max(0.5, last[1] - self.decreasing_e)
            self.e = min(0.1, last[2] + self.decreasing_e)

        if last[0] >= self.good_agreement_u:
            self.min = last[1]
            self.e = last[2]

    def data_path(self, file_name: str) -> str:
        """
            Get the path of the given file of the opponent in the storage.

            :param file_name: *m_data* (outcomes and parameters) or *c_data* (stop-learning conditions)
            :return: Path of the file
        """
        return os.path.join(self.storage_dir, f"{file_name}_{self.other}")

    def return_saved_data(self, file_name: str) -> Dict[str, object]:
        """
            Load the given saved file of the opponent.

            :param file_name: *m_data* or *c_data*
            :return: Saved data of the opponent, or an empty dictionary if it does not exist
        """
        if not os.path.isfile(self.data_path(file_name)):
            return {}

        with open(self.data_path(file_name), "r") as file:
            return json.load(file)

    def save_data(self):
        """
            Save the stop-learning condition, the agreement utility and the parameters of this negotiation.

            :return: Nothing
        """
        c_data = self.return_saved_data("c_data")
        c_data[self.other] = self.condition_d

        with open(self.data_path("c_data"), "w") as file:
            json.dump(c_data, file, indent=2)

        m_data = self.return_saved_data("m_data")
        m_data.setdefault(self.other, []).append((self.agreement_utility, self.min, self.e))

        with open(self.data_path("m_data"), "w") as file:
            json.dump(m_data, file, indent=2)

    def ff(self, ll, n):
        x_list = []
        for x in ll[::-1]:
            if x[1] == n:
                x_list.append(x[0])
            else:
                break
        if len(x_list) > 0:
            m = np.mean(x_list)
        else:
            m = 0.8
        return m

    def f(self, t, k, e):
        return k + (1 - k) * (t ** (1 / e))

    def p(self, min1, max1, e, t):
        return min1 + (1 - self.f(t, 0, e)) * (max1 - min1)
