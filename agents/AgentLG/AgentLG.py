from typing import Optional

import nenv
from nenv import Action, Bid
from agents.AgentLG.BidChooser import BidChooser
from agents.AgentLG.OpponentBids import OpponentBids


class AgentLG(nenv.AbstractAgent):
    """
        **AgentLG by Luba Golosman**:
            AgentLG offers the bids above a utility threshold in descending order of utility, and restarts from the best
            bid when it reaches the lowest bid it allows. It slowly allows lower bids over time: until 0.6 of the
            negotiation time, one utility level in each 0.1 of the time; after that, depending on whether the opponent
            offers better bids. The bids for the extension are selected by the value frequencies of the opponent's bids.
            It repeats its last bid once the opponent has offered it, and offers the best received bid at the very end.
            [Williams2014]_

        ANAC 2012 runner-up.

        .. [Williams2014] Williams, C.R., Robu, V., Gerding, E.H., Jennings, N.R. (2014). An Overview of the Results and Insights from the Third Automated Negotiating Agents Competition (ANAC2012). In: Marsa-Maestre, I., Lopez-Carmona, M., Ito, T., Zhang, M., Bai, Q., Fujita, K. (eds) Novel Insights in Agent-based Complex Automated Negotiation. Studies in Computational Intelligence, vol 535. Springer, Tokyo. <https://doi.org/10.1007/978-4-431-54758-7_9>
    """

    myLastBid: Optional[Bid]            #: My last offered bid
    bidChooser: BidChooser              #: Bidding strategy
    oppenentsBid: OpponentBids          #: Received bids and their statistics
    bidLast: bool                       #: Whether the opponent has offered my last bid

    @property
    def name(self) -> str:
        return "AgentLG"

    def initiate(self, opponent_name: Optional[str]):
        self.myLastBid = None
        self.bidLast = False
        self.oppenentsBid = OpponentBids(self.preference)
        self.bidChooser = BidChooser(self.preference, self.oppenentsBid)

    def receive_offer(self, bid: Bid, t: float):
        self.oppenentsBid.addBid(bid)

    def act(self, t: float) -> Action:
        # Start with the best bid
        if self.myLastBid is None or not self.can_accept():
            return self.offer(self.preference.bids[0])

        opponentUtility = self.preference.get_utility(self.last_received_bids[-1])
        myUtility = self.preference.get_utility(self.myLastBid)

        # Acceptance
        if opponentUtility >= myUtility * 0.99 or (t > 0.999 and opponentUtility >= myUtility * 0.9) or \
                self.bidChooser.getMyBidsMinUtility() <= opponentUtility:
            return self.accept_action

        # Bidding
        if self.bidLast:
            return self.offer(self.myLastBid)

        if t < 0.6:
            return self.offer(self.bidChooser.getNextOptimicalBid(t))

        if t >= 0.9995:
            bid = self.oppenentsBid.maxUtilityBidForMe

            if self.preference.get_utility(bid) < self.preference.reservation_value:
                bid = self.bidChooser.getMyminBidfromBids()

            return self.offer(bid)

        return self.offer(self.bidChooser.getNextBid(t))

    def offer(self, bid: Bid) -> Action:
        """
            Make an offer. If the opponent has already offered this bid, AgentLG will repeat it.

            :param bid: Bid to offer
            :return: Offer
        """
        self.myLastBid = bid

        if bid in self.oppenentsBid.oppBids:
            self.bidLast = True

        return nenv.Offer(bid)
