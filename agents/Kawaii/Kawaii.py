from typing import Optional
import nenv
from agents.Kawaii.NegotiatingInfo import NegotiatingInfo
from agents.Kawaii.BidSearch import BidSearch
from agents.Kawaii.Strategy import Strategy
from nenv.utils import reservation_floor


class Kawaii(nenv.AbstractAgent):
    """
        **Kawaii**:
            Kawaii accepts an offer whose utility is above its threshold, which decreases from 1 to 0.8 over time
            (:math:`1 - 0.2 t^2`). It offers a bid above this threshold, searched by relative utility in linear
            utility spaces and by Simulated Annealing otherwise. [Baarslag2015]_

        ANAC 2015 individual utility category finalist.

        .. [Baarslag2015] Baarslag, T., Aydoğan, R., Hindriks, K. V., Fujita, K., Ito, T., & Jonker, C. M. (2015). The Automated Negotiating Agents Competition, 2010–2015. AI Magazine, 36(4), 115-118. <https://doi.org/10.1609/aimag.v36i4.2609>
    """
    negotiatingInfo: NegotiatingInfo
    bidSearch: BidSearch
    strategy: Strategy
    offeredBid: Optional[nenv.Bid]

    def initiate(self, opponent_name: Optional[str]):
        self.negotiatingInfo = NegotiatingInfo(self.preference)

        self.bidSearch = BidSearch(self.preference, self.negotiatingInfo)
        self.strategy = Strategy(self.preference, self.negotiatingInfo)

        self.offeredBid = None

    @property
    def name(self) -> str:
        return "Kawaii"

    @reservation_floor
    def act(self, t: float) -> nenv.Action:
        if self.can_accept() and self.strategy.selectAccept(self.offeredBid, t):
            return self.accept_action

        return self.OfferAction(t)

    def OfferAction(self, t: float):
        offeredBid = self.bidSearch.getBid(self.preference.get_random_bid(), self.strategy.getThreshold(t))

        self.negotiatingInfo.MyBidHistory.append(offeredBid)

        return nenv.Offer(offeredBid)

    def receive_offer(self, bid: nenv.Bid, t: float):
        sender = "OpponentAgent"

        if sender not in self.negotiatingInfo.opponents:
            self.negotiatingInfo.initOpponent(sender)

        self.offeredBid = bid.copy()

        self.negotiatingInfo.opponentsBool[sender] = False

