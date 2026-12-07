from typing import List

import nenv
from opponent_models import BuyogOpponentModel
from agents.NiceTitForTat.helpers.BidHistory import BidHistory


class OpponentInfo:
    agentID: str
    agentBidHistory: BidHistory
    bestBids: BidHistory
    opponent_model: BuyogOpponentModel
    pref: nenv.EstimatedPreference
    leniency: float
    domainCompetitiveness: float
    agentDifficulty: float
    bestBid: nenv.Bid
    bidPointWeights: List[int]

    def __init__(self, agentID: str, pref: nenv.Preference):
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
