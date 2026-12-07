from typing import Optional
import nenv
from agents.AgentKN.etc.negotiatingInfo import negotiatingInfo
from agents.AgentKN.etc.bidSearch import bidSearch
from agents.AgentKN.etc.negotiationStrategy import strategy
from nenv import Bid
from nenv.utils import reservation_floor


class AgentKN(nenv.AbstractAgent):
    r"""
        **AgentKN by Keita Nakamura**:
            AgentKN searches 10 bids that maximize its own utility via Simulated Annealing, and offers the one with the
            best score, which combines its own utility with how frequently the opponent has offered the values of the
            bid. It accepts an offer whose utility exceeds a threshold that concedes over time towards the estimated
            maximum utility that the opponent may offer. [Aydogan2021]_

            In searching the local-optimal bids, it searches 10 bids that maximize its own utility while randomly
            shifting the initial bid. Then, it sorts these bids by the following score:
            :math:`utility + 0.1^{\log_{10} frequency + 1} \cdot frequency \cdot utility`, where *utility* is its own
            utility and *frequency* is the sum of the number of times the opponent offered the issue values of the bid
            in the previous rounds. The acceptance threshold is :math:`threshold(t) = 1 - (1 - e_{max}(t)) \cdot
            t^{\alpha}`, where :math:`e_{max}(t)` is the estimated maximum utility of the opponent's offers and
            :math:`\alpha > 1` is the concession parameter towards :math:`e_{max}(t)`. It estimates the maximum utility
            that the opponent may offer as follows:

            .. math::
                e_{max}(t) = \mu(t) + (1 - \mu(t)) d(t)

                d(t) = \frac{\sqrt{3} \sigma(t)}{\sqrt{\mu(t) (1 - \mu(t))}}

            where :math:`\mu(t)` is the average utility of the opponent's offers, :math:`d(t)` is the estimated width
            of the bid range of the opponent, which uses the concession strategy, and :math:`\sigma(t)` is the standard
            deviation of the utilities of the opponent's offers.

        ANAC 2017 Nash product category runner-up.

        .. [Aydogan2021] Reyhan Aydoğan, Katsuhide Fujita, Tim Baarslag, Catholijn M. Jonker, and Takayuki Ito. ANAC 2017: Repeated multilateral negotiation league. In Advances in Auto- mated Negotiations, pages 101–115, Singapore, 2021. Springer Singapore.
    """
    negotiatingInfo: negotiatingInfo
    bidSearch: bidSearch
    negotiatingStrategy: strategy
    mLastReceivedBid: Optional[nenv.Bid]
    mOfferedBid: Optional[nenv.Bid]
    nrChosenActions: int
    history: list

    @property
    def name(self) -> str:
        return "AgentKN"

    def initiate(self, opponent_name: Optional[str]):
        self.mOfferedBid = None
        self.mLastReceivedBid = None
        self.nrChosenActions = 0

        self.negotiatingInfo = negotiatingInfo(self.preference)
        self.bidSearch = bidSearch(self.preference, self.negotiatingInfo)
        self.negotiatingStrategy = strategy(self.preference, self.negotiatingInfo)
        self.history = []
        self.negotiatingInfo.updateOpponentsNum(1)

    @reservation_floor
    def act(self, t: float) -> nenv.Action:
        self.negotiatingInfo.updateTimeScale(t)

        if self.can_accept() and self.negotiatingStrategy.selectAccept(self.mOfferedBid, t):
            return self.accept_action
        else:
            return self.OfferAction(t)

    def OfferAction(self, t: float) -> nenv.Action:
        offerBid = self.bidSearch.getBid(self.preference.get_random_bid(), self.negotiatingStrategy.getThreshold(t))

        self.negotiatingInfo.updateMyBidHistory(offerBid)

        return nenv.Offer(offerBid)

    def receive_offer(self, bid: Bid, t: float):
        sender = "OpponentAgent"

        if sender not in self.negotiatingInfo.opponents:
            self.negotiatingInfo.initOpponent(sender)

        self.mOfferedBid = bid.copy()
        self.negotiatingInfo.updateInfo(sender, bid)
        self.negotiatingInfo.updateOfferedValueNum(sender, bid, t)
