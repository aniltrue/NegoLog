import json
import os
import random
from typing import List, Optional, Set

import nenv
from nenv import Action, Bid
from opponent_models import ANLFrequencyOpponentModel
from nenv.utils import reservation_floor


class AntHeartAgent(nenv.AbstractAgent):
    """
        **AntHeartAgent by Kaiyou Lei, Qiuhui Shi, Daqian Li, Qisong Sun and Hang Liu**:
            AntHeartAgent extends the MiCRO strategy [deJonge2022]_: it proposes its bids one by one in the order of
            decreasing utility, as long as the opponent keeps making new proposals as well; otherwise, it repeats one of
            its previous proposals. After half of the time, it may skip a bid to propose the one with the higher
            estimated utility for the opponent. After 90% of the time, it concedes in larger steps (*MaCRO*, 10 bids by
            default) in a domain with more than 30 bids. It accepts an offer which is at least as good as its next
            proposal (or its last proposal if the opponent has not made enough new proposals). With learning, it
            enlarges the MaCRO step after the failed negotiations with the same opponent. [ANAC2023]_

        ANAC 2023 (ANL) social welfare winner (Ant Group).

        **Learning**: AntHeartAgent saves the number of agreements, the average number of the unique bids received
        after 90% of the time and the MaCRO step for each opponent (i.e., *<storage_dir>/<opponent name>.json*). After
        more than 10 negotiations with the same opponent, if the last one failed and less than 75% of them reached an
        agreement, it increases the MaCRO step by 5 (by 3 if the opponent made at least 50 unique bids at the end), up
        to 20. Without learning, the default MaCRO step (10) is used.

        *Note*: As in the original, the reservation value is taken as 0, and the opponent's utility is estimated by the
        frequency model of the ANL template agent. The index of the bid to propose is limited to the worst bid.

        .. [deJonge2022] Dave de Jonge. An analysis of the linear bilateral ANAC domains using the MiCRO benchmark strategy. In Luc De Raedt, editor, Proceedings of the Thirty-First International Joint Conference on Artificial Intelligence, IJCAI 2022, Vienna, Austria, 23-29 July 2022, pages 223–229. ijcai.org, 2022.
        .. [ANAC2023] ANAC 2023 Automated Negotiation League (ANL) results. <https://web.tuat.ac.jp/~katfuji/ANAC2023/>
    """

    TIME_TO_CONCEDE: float = 0.9            #: Time to switch to MaCRO
    MIN_DOMAIN_SIZE: int = 30               #: MaCRO and the step selection are used only in larger domains
    reservation_value: float = 0.           #: Reservation value of the original

    opponent_model: ANLFrequencyOpponentModel   #: Frequency-based opponent model of the ANL template agent
    received_bids: Set[Bid]                 #: Unique received bids
    last_received: Set[Bid]                 #: Unique bids received after the time to concede
    bid_index_list: List[int]               #: Indices of the proposed bids (by conceding)
    micro_index: int                        #: Index of the next MiCRO bid
    micro_step: int                         #: Step of MiCRO
    macro_index: Optional[int]              #: Index of the next MaCRO bid, None until MaCRO starts
    macro_step: int                         #: Step of MaCRO
    rounds_count: int                       #: Number of turns of the agent
    agreement: int                          #: 1 if the negotiation ends with an agreement, otherwise 0
    number_of_agreement: int                #: Number of agreements with the opponent
    number_of_last_bids: float              #: Average number of the unique bids received after the time to concede
    rounds_at_finish: float                 #: Average number of rounds
    number_of_times: int                    #: Number of negotiations with the opponent
    last_agreement: int                     #: Whether the last negotiation with the opponent reached an agreement
    data_path: Optional[str]                #: File of the opponent in the storage, None without learning

    @property
    def name(self) -> str:
        return "AntHeartAgent"

    def initiate(self, opponent_name: Optional[str]):
        self.opponent_model = ANLFrequencyOpponentModel(self.preference)
        self.received_bids = set()
        self.last_received = set()
        self.bid_index_list = []
        self.micro_index = 0
        self.micro_step = 1
        self.macro_index = None
        self.macro_step = 10
        self.rounds_count = 0
        self.agreement = 0
        self.number_of_agreement = 0
        self.number_of_last_bids = 0.
        self.rounds_at_finish = 0.
        self.number_of_times = 0
        self.last_agreement = 0
        self.data_path = None

        if self.storage_dir is not None and opponent_name is not None:  # Learning is enabled
            self.data_path = os.path.join(self.storage_dir, f"{opponent_name}.json")

            self.load_data()
            self.generate_macro_step()

    def load_data(self):
        """
            Load the saved data of the opponent.

            :return: Nothing
        """
        if not os.path.isfile(self.data_path):  # First negotiation with the opponent
            return

        with open(self.data_path, "r") as f:
            session = json.load(f)["sessions"][0]

        self.number_of_agreement = session["numberOfAgreement"]
        self.rounds_at_finish = session["roundsAtFinish"]
        self.number_of_last_bids = session["numberOfLastBids"]
        self.macro_step = session["usingStep"]
        self.number_of_times = session["numberOfTimes"]
        self.last_agreement = session["lastAgreement"]

    def generate_macro_step(self):
        """
            Increase the MaCRO step if the negotiations with the opponent often fail.

            :return: Nothing
        """
        if self.number_of_times > 10 and self.last_agreement == 0 and \
                self.number_of_agreement / self.number_of_times < 0.75:
            self.macro_step += 5 if self.number_of_last_bids < 50 else 3
            self.macro_step = min(self.macro_step, 20)

    def receive_offer(self, bid: Bid, t: float):
        self.opponent_model.update(bid, t)
        self.received_bids.add(bid)

        if t > self.TIME_TO_CONCEDE:
            self.last_received.add(bid)

    @reservation_floor
    def act(self, t: float) -> Action:
        self.rounds_count += 1

        if t > self.TIME_TO_CONCEDE and len(self.preference.bids) > self.MIN_DOMAIN_SIZE:
            if self.macro_index is None:  # MaCRO starts from the MiCRO index
                self.macro_index = self.micro_index + self.macro_step

            return self.propose(t, macro=True)

        return self.propose(t, macro=False)

    def bid_at(self, index: int) -> Bid:
        """
            Get the bid at the given index in the order of decreasing utility, limited to the worst bid.

            :param index: Index of the bid (negative indices count from the end)
            :return: The bid at the index, or the worst bid if the index is too large
        """
        return self.preference.bids[min(index, len(self.preference.bids) - 1)]

    def propose(self, t: float, macro: bool) -> Action:
        """
            The MiCRO (or MaCRO) strategy: accept, concede to the next bid or repeat a previous proposal.

            :param t: Current negotiation time
            :param macro: Whether the MaCRO step is used
            :return: Action
        """
        index = self.macro_index if macro else self.micro_index
        step = self.macro_step if macro else self.micro_step
        ready_to_concede = len(self.bid_index_list) <= len(self.received_bids)

        # Accept if the offer is at least as good as the next proposal (or the last one)
        if self.can_accept():
            utility = self.last_received_bids[-1].utility
            lowest_acceptable = self.bid_at(index if ready_to_concede else index - step)

            if utility > self.reservation_value and utility >= lowest_acceptable.utility:
                return self.accept_action

        next_bid = self.bid_at(index)

        if ready_to_concede and next_bid.utility > self.reservation_value:
            self.bid_index_list.append(index)

            if macro:
                self.macro_index += self.macro_step
            else:
                if t < 0.5:
                    self.micro_step = 1
                elif len(self.preference.bids) > self.MIN_DOMAIN_SIZE:
                    self.generate_micro_step()

                self.micro_index += self.micro_step

            return nenv.Offer(next_bid)

        # Repeat a previous proposal
        if len(self.bid_index_list) == 0:
            return nenv.Offer(self.preference.bids[0])

        return nenv.Offer(self.bid_at(self.bid_index_list[random.randint(0, len(self.bid_index_list) - 1)]))

    def generate_micro_step(self):
        """
            Skip one bid if the bid after it has a higher estimated utility for the opponent.

            :return: Nothing
        """
        max_utility = 0.

        for i in range(self.micro_index + 1, self.micro_index + 3):
            utility = self.opponent_model.preference.get_utility(self.bid_at(i))

            if utility > max_utility:
                max_utility = utility
                self.micro_step = i - self.micro_index

    def terminate(self, is_accepted: bool, opponent_name: Optional[str], t: float):
        if self.data_path is None:  # Learning is disabled
            return

        if is_accepted:
            self.number_of_agreement += 1
            self.agreement = 1

        session = {
            "numberOfAgreement": self.number_of_agreement,
            "numberOfLastBids": (self.number_of_last_bids * self.number_of_times + len(self.last_received)) /
                                (self.number_of_times + 1),
            "roundsAtFinish": (self.rounds_at_finish * self.number_of_times + self.rounds_count * 2) /
                              (self.number_of_times + 1),
            "usingStep": self.macro_step,
            "numberOfTimes": self.number_of_times + 1,
            "lastAgreement": self.agreement
        }

        with open(self.data_path, "w") as f:
            f.write(json.dumps({"sessions": [session]}, sort_keys=True, indent=4))
