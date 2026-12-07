from typing import List, Optional

import nenv
from opponent_models import BuyogOpponentModel
from agents.NiceTitForTat.helpers.BidHistory import BidHistory


class OpponentInfo:
    """
        The information of AgentBuyog about an opponent: its offers, its best offers so far, its estimated preferences,
        leniency, domain competitiveness and difficulty.
    """
    agentID: str                                #: The ID of the opponent
    agentBidHistory: BidHistory                 #: The offers of the opponent
    bestBids: BidHistory                        #: The best offer of the opponent so far, at each offer
    opponent_model: BuyogOpponentModel          #: The opponent model
    pref: nenv.EstimatedPreference              #: The estimated preferences of the opponent
    leniency: Optional[float]                   #: The leniency of the opponent
    domainCompetitiveness: Optional[float]      #: The domain competitiveness
    agentDifficulty: Optional[float]            #: The difficulty of the opponent
    bestBid: Optional[nenv.Bid]                 #: The best offer of the opponent so far
    bidPointWeights: List[int]                  #: The weights of the data points of the regression

    def __init__(self, agentID: str, pref: nenv.Preference):
        """
            Constructor

            :param agentID: The ID of the opponent
            :param pref: The preferences of the agent, which give the domain information
        """
        self.agentID = agentID
        self.agentBidHistory = BidHistory()
        self.bestBids = BidHistory()
        self.bestBid = None
        self.domainCompetitiveness = None
        self.leniency = None
        self.opponent_model = BuyogOpponentModel(pref)
        self.pref = self.opponent_model.preference
        self.bidPointWeights = []
        self.agentDifficulty = None

    def containsBid(self, bid: nenv.Bid) -> bool:
        """
            Whether the opponent has offered the given bid

            :param bid: The bid
            :return: Whether the bid is in the offers of the opponent
        """
        return any(bidDetails.bid == bid for bidDetails in self.agentBidHistory.history)
