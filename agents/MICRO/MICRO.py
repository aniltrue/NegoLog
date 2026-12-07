import random
from typing import List, Optional, Set

import nenv
from nenv import Action, Bid


class MICROAgent(nenv.AbstractAgent):
    """
        **MiCRO agent by Dave de Jonge**:
            MiCRO Agent concedes only when the opponent concedes. [deJonge2022]_

            It proposes its bids one by one in the order of decreasing utility, as long as the opponent keeps making new
            proposals as well: if the number of its unique proposals (*m*) is not higher than the number of the unique
            offers received from the opponent (*n*), it proposes its next bid; otherwise, it repeats one of its
            previous proposals randomly. It accepts an offer which is at least as good as its next bid (if
            :math:`m \\leq n`) or as its lowest proposal so far (if :math:`m > n`), and above the reservation value.

        ANAC 2023 (ANL) individual utility runner-up.

        *Note*: As in the ANAC 2023 implementation, among the bids with the same utility, a bid which has been already
        offered by the opponent is proposed first.

        .. [deJonge2022] Dave de Jonge. An analysis of the linear bilateral ANAC domains using the MiCRO benchmark strategy. In Luc De Raedt, editor, Proceedings of the Thirty-First International Joint Conference on Artificial Intelligence, IJCAI 2022, Vienna, Austria, 23-29 July 2022, pages 223–229. ijcai.org, 2022.
    """
    bids: List[Bid]                 #: All bids in the order of decreasing utility
    index: int                      #: Number of the unique proposals made by the agent (m)
    received_bids: Set[Bid]         #: Unique received bids

    @property
    def name(self) -> str:
        return "MiCRO"

    def initiate(self, opponent_name: Optional[str]):
        self.bids = list(self.preference.bids)
        self.index = 0
        self.received_bids = set()

    def receive_offer(self, bid: Bid, t: float):
        self.received_bids.add(bid)

    def act(self, t: float) -> Action:
        ready_to_concede = self.index <= len(self.received_bids)
        reservation_value = self.preference.reservation_value

        # Accept if the offer is at least as good as the lowest bid that the agent is willing to propose
        if self.can_accept():
            utility = self.last_received_bids[-1].utility
            lowest_acceptable = self.bids[min(self.index, len(self.bids) - 1)] if ready_to_concede \
                else self.bids[self.index - 1]

            if utility > reservation_value and utility >= lowest_acceptable.utility:
                return self.accept_action

        # Propose the next bid if the opponent made enough new offers
        if ready_to_concede and self.index < len(self.bids) and self.bids[self.index].utility > reservation_value:
            self.propose_received_alternative()
            self.index += 1

            return nenv.Offer(self.bids[self.index - 1])

        # Otherwise, repeat a random previous proposal
        if self.index == 0:
            return nenv.Offer(self.bids[0])

        return nenv.Offer(self.bids[random.randint(0, self.index - 1)])

    def propose_received_alternative(self):
        """
            If a bid with the same utility as the next bid has been already offered by the opponent, swap it with the
            next bid, so that it is proposed first.

            :return: Nothing
        """
        next_utility = self.bids[self.index].utility

        for i in range(self.index + 1, len(self.bids)):
            if self.bids[i].utility != next_utility:
                break

            if self.bids[i] in self.received_bids:
                self.bids[self.index], self.bids[i] = self.bids[i], self.bids[self.index]
                break
