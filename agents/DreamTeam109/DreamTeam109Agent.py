import json
import math
import os
import random
from typing import Dict, List, Optional

import nenv
from nenv import Action, Bid
from nenv.utils import reservation_floor


class DreamTeam109Agent(nenv.AbstractAgent):
    """
        **DreamTeam109Agent by DreamTeam109**:
            DreamTeam109Agent is a hardliner which offers a random bid among its best bids (the top 1/300 of the bid
            space, at least 5 bids) and accepts an offer which is at least as good as the worst of these bids. It
            learns across the negotiations with the same opponent: after failures, it offers the best received bid and
            accepts an offer in its top 20% of the bid space in the last rounds, and finally accepts any offer in the
            last round; after low utilities, it offers among more bids. [Aydogan2023]_

        ANAC 2022 (ANL) individual utility and social welfare winner (College of Management Academic Studies).

        **Learning**: DreamTeam109Agent saves the outcome of each negotiation into a file for each opponent (i.e.,
        *<storage_dir>/<opponent name>.json*). Based on the number of the failed negotiations with the same opponent
        (0, 1, 2 and 3+), it offers the best received bid and accepts an offer in its top 20% of the bid space in the
        last :math:`5k` rounds (:math:`k` = 0, 1, 1.1, 1.1), and accepts any offer in the last :math:`k'` rounds
        (:math:`k'` = 0, 0, 1, 1.1). Based on the number of the negotiations with a low utility (< 0.5) (0, 1 and 2+),
        it offers among the top 1/300, 1/100 and 1/30 of the bid space. Without learning (or in the first negotiation
        with an opponent), :math:`k = k' = 0`, i.e., it never concedes; only in its first turn, it uses the thresholds
        0.98 and 0.95 of the normalized time, since the duration of a round is not estimated yet.

        *Note*: The remaining rounds are estimated from the average duration of the last three rounds of the agent in
        terms of normalized time. In the original, the learned data is loaded when the opponent's first action is
        received; since the opponent is known before the negotiation in NegoLog, it is loaded in *initiate*. The
        opponent model of the original is not used by its strategy, so it is not implemented.

        .. [Aydogan2023] Aydoğan, R., Baarslag, T., Fujita, K., Hoos, H.H., Jonker, C.M., Mohammad, Y., Renting, B.M. (2023). The 13th International Automated Negotiating Agent Competition Challenges and Results. In: Recent Advances in Agent-Based Negotiation: Applications and Competition Challenges. IJCAI 2022. Studies in Computational Intelligence, vol 1092. Springer, Singapore. <https://doi.org/10.1007/978-981-99-0561-4_5>
    """

    ACCEPT_LEVELS: List[float] = [0., 0., 1., 1.1]      #: Remaining rounds to accept any offer after 0, 1, 2, 3+ failures
    LIGHT_ACCEPT_LEVELS: List[float] = [0., 1., 1.1]    #: Factor of the light acceptance after 0, 1, 2+ failures
    TOP_BIDS_LEVELS: List[float] = [1. / 300., 1. / 100., 1. / 30.]  #: Ratio of the top bids after 0, 1, 2+ low utilities

    min_util: float                             #: Utility of the worst top bid, 0.9 until the first offer
    num_of_top_bids: Optional[float]            #: Number of the top bids, None until the first offer
    top_bids_percentage: float                  #: Ratio of the top bids in the bid space
    force_accept_at_remaining_turns: float      #: Remaining rounds to accept any offer
    force_accept_at_remaining_turns_light: float    #: Factor of the remaining rounds for the light acceptance
    round_times: List[float]                    #: Normalized durations between the turns of the agent
    last_time: Optional[float]                  #: Time of the last turn
    avg_time: Optional[float]                   #: Average duration of the last three rounds
    opponent_best_bid: Optional[Bid]            #: The best received bid
    did_accept: bool                            #: Whether the agent accepted the opponent's offer
    last_offer: Optional[Bid]                   #: The last offered bid
    data_dict: Dict[str, list]                  #: Saved sessions with the opponent
    data_path: Optional[str]                    #: File of the opponent in the storage, None without learning

    @property
    def name(self) -> str:
        return "DreamTeam109Agent"

    def initiate(self, opponent_name: Optional[str]):
        self.min_util = 0.9
        self.num_of_top_bids = None
        self.top_bids_percentage = 1. / 300.
        self.force_accept_at_remaining_turns = 1.
        self.force_accept_at_remaining_turns_light = 1.
        self.round_times = []
        self.last_time = None
        self.avg_time = None
        self.opponent_best_bid = None
        self.did_accept = False
        self.last_offer = None
        self.data_dict = {"sessions": []}
        self.data_path = None

        if self.storage_dir is not None and opponent_name is not None:  # Learning is enabled
            self.data_path = os.path.join(self.storage_dir, f"{opponent_name}.json")

            if os.path.isfile(self.data_path):
                with open(self.data_path, "r") as f:
                    self.data_dict = json.load(f)

        # Without any saved session, as in the first negotiation with an opponent
        self.learn_from_past_sessions(self.data_dict["sessions"])

    def learn_from_past_sessions(self, sessions: List[dict]):
        """
            Set the acceptance and the bidding parameters based on the number of failures and low utilities.

            :param sessions: Saved sessions with the opponent
            :return: Nothing
        """
        failures = len([session for session in sessions if session["utilityAtFinish"] == 0])
        low_utilities = len([session for session in sessions if session["utilityAtFinish"] < 0.5])

        self.force_accept_at_remaining_turns = self.ACCEPT_LEVELS[min(len(self.ACCEPT_LEVELS) - 1, failures)]
        self.force_accept_at_remaining_turns_light = self.LIGHT_ACCEPT_LEVELS[min(len(self.LIGHT_ACCEPT_LEVELS) - 1,
                                                                                  failures)]
        self.top_bids_percentage = self.TOP_BIDS_LEVELS[min(len(self.TOP_BIDS_LEVELS) - 1, low_utilities)]

    def receive_offer(self, bid: Bid, t: float):
        if self.opponent_best_bid is None or bid.utility > self.opponent_best_bid.utility:
            self.opponent_best_bid = bid

    @reservation_floor
    def act(self, t: float) -> Action:
        # Average duration of the last three rounds (divided by 3 as in the original)
        if self.last_time is not None:
            self.round_times.append(t - self.last_time)
            self.avg_time = sum(self.round_times[-3:]) / 3.

        self.last_time = t

        if self.can_accept() and self.accept_condition(t, self.last_received_bids[-1]):
            self.did_accept = True

            return self.accept_action

        self.last_offer = self.find_bid(t)

        return nenv.Offer(self.last_offer)

    def light_threshold(self) -> float:
        """
            Calculate the time to start the light acceptance and to offer the best received bid.

            :return: Time of the light threshold
        """
        if self.avg_time is None:
            return 0.95

        return 1. - 5. * self.force_accept_at_remaining_turns_light * self.avg_time

    def accept_condition(self, t: float, bid: Bid) -> bool:
        """
            Accept if the offer is at least as good as the worst top bid, or any offer in the last rounds, or an offer
            in the top 20% of the bid space after the light threshold.

            :param t: Current negotiation time
            :param bid: Received bid
            :return: Whether the offer is accepted
        """
        threshold = 0.98

        if self.avg_time is not None:
            threshold = 1. - self.force_accept_at_remaining_turns * self.avg_time

        if bid.utility >= self.min_util or t >= threshold:
            return True

        bids = self.preference.bids

        return t > self.light_threshold() and bid.utility >= bids[math.floor(len(bids) / 5) - 1].utility

    def find_bid(self, t: float) -> Bid:
        """
            Offer a random bid among the top bids, or the best received bid after the light threshold.

            :param t: Current negotiation time
            :return: Bid to offer
        """
        bids = self.preference.bids

        if self.num_of_top_bids is None:
            self.num_of_top_bids = max(5, len(bids) * self.top_bids_percentage)

        if not self.can_accept():
            return bids[0]

        if t > self.light_threshold():
            return self.opponent_best_bid

        if len(bids) < self.num_of_top_bids:
            self.num_of_top_bids = len(bids) / 2

        self.min_util = bids[math.floor(self.num_of_top_bids) - 1].utility

        return bids[random.randint(0, math.floor(self.num_of_top_bids) - 1)]

    def terminate(self, is_accepted: bool, opponent_name: Optional[str], t: float):
        if self.data_path is None:  # Learning is disabled
            return

        utility_at_finish = 0.

        if is_accepted:  # Utility of the agreement
            utility_at_finish = (self.last_received_bids[-1] if self.did_accept else self.last_offer).utility

        self.data_dict["sessions"].append({
            "progressAtFinish": t,
            "utilityAtFinish": utility_at_finish,
            "didAccept": self.did_accept,
            "isGood": utility_at_finish >= self.min_util,
            "topBidsPercentage": self.top_bids_percentage,
            "forceAcceptAtRemainingTurns": self.force_accept_at_remaining_turns
        })

        with open(self.data_path, "w") as f:
            f.write(json.dumps(self.data_dict, sort_keys=True, indent=4))
