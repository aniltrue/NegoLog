import math
import random
from typing import Dict, Optional

import nenv
from nenv.BidSpace import BidSpace
from agents.AgentBuyog.Regression import Regression
from agents.AgentBuyog.OpponentInfo import OpponentInfo
from agents.NiceTitForTat.helpers.BidHistory import BidHistory, BidDetails


class AgentBuyog(nenv.AbstractAgent):
    """
        **AgentBuyog**:
            AgentBuyog estimates the concession function of the opponent via a weighted regression on the opponent's
            offers, and the opponent's preferences via the Buyog opponent model. It concedes over time towards a
            minimum utility depending on the opponent's leniency and the estimated Kalai point, and offers the bid
            closest to the Kalai point above its threshold. [Fujita2017]_

        ANAC 2015 individual utility category finalist.

        **Note**: The original agent was developed for multilateral negotiations (i.e., two opponents). Since NegoLog
        provides bilateral negotiations, the agent models a single opponent and the common bids of the opponents are
        ignored.

        .. [Fujita2017] Fujita, K., Aydoğan, R., Baarslag, T., Hindriks, K., Ito, T., Jonker, C. (2017). The Sixth Automated Negotiating Agents Competition (ANAC 2015). In: Fujita, K., et al. Modern Approaches to Agent-based Complex Automated Negotiation. Studies in Computational Intelligence, vol 674. Springer, Cham. https://doi.org/10.1007/978-3-319-51563-2_9
    """
    alphaDefault: float
    betaDefault: float
    minimumHistorySize: float
    maxWeightForBidPoint: int
    leniencyAdjuster: float
    domainWeightController: float
    timeConcessionController: float
    lastSecondConcessionFactor: float
    kalaiPointCorrection: float
    kalaiPointUpdate: Dict[str, int]
    infoA: Optional[OpponentInfo]
    myBidHistory: BidHistory
    totalHistory: BidHistory
    initialized: bool
    numberOfRounds: int

    def initiate(self, opponent_name: Optional[str]):
        self.alphaDefault = 0.
        self.betaDefault = 0.
        self.minimumHistorySize = 50
        self.maxWeightForBidPoint = 300
        self.leniencyAdjuster = 1.
        self.domainWeightController = 1.75
        self.timeConcessionController = 1.8
        self.lastSecondConcessionFactor = 0.5
        self.kalaiPointCorrection = 0.1
        self.kalaiPointUpdate = {}
        self.infoA = None
        self.totalHistory = BidHistory()
        self.myBidHistory = BidHistory()
        self.initialized = False
        self.numberOfRounds = 0

    @property
    def name(self) -> str:
        return "AgentBuyog"

    def act(self, t: float) -> nenv.Action:
        self.numberOfRounds += 1

        timePerRound = t / self.numberOfRounds
        remainingRounds = (1 - t) / (timePerRound + 1e-10)

        bestBid = None
        minimumPoint = 1. * 0.7 + self.preference.reservation_value * 0.3
        mostRecentBidsUtility = 0.

        if len(self.totalHistory.history) > 0:
            mostRecentBidsUtility = self.totalHistory.history[-1].utility

        if self.infoA is not None and self.infoA.agentDifficulty is not None:
            minimumPoint = 1 * self.infoA.agentDifficulty

        acceptanceThreshold = minimumPoint + (1 - minimumPoint) * (1 - math.pow(t, self.timeConcessionController))

        if remainingRounds <= 3:
            acceptanceThreshold = acceptanceThreshold * self.lastSecondConcessionFactor

        if acceptanceThreshold < self.preference.reservation_value:
            acceptanceThreshold = self.preference.reservation_value

        if self.can_accept() and mostRecentBidsUtility >= acceptanceThreshold and remainingRounds <= 3:
            return self.accept_action

        bidsInWindow = [BidDetails(bid, bid.utility, t) for bid in self.preference.get_bids_at(acceptanceThreshold, 0., 1.)]
        bestBid = self.getBestBidFromList(bidsInWindow)

        if self.can_accept() and mostRecentBidsUtility >= acceptanceThreshold and mostRecentBidsUtility >= bestBid.utility:
            return self.accept_action

        self.totalHistory.add(bestBid)

        return nenv.Offer(bestBid.bid)

    def getBestBidFromList(self, bidsInWindow: list):
        if self.infoA is None or self.infoA.agentDifficulty is None:
            return random.choice(bidsInWindow)

        bestBid = self.findNearestBidToKalai(bidsInWindow, 1.)

        return bestBid

    def findNearestBidToKalai(self, bidsInWindow: list, infoAKalai: float):
        nearestBid: BidDetails = bidsInWindow[0]
        shortestDistance: float = self.getDistance(nearestBid, infoAKalai)

        for bid in bidsInWindow:
            bidDistance = self.getDistance(bid, infoAKalai)

            if bidDistance < shortestDistance:
                shortestDistance = bidDistance
                nearestBid = bid

        return nearestBid

    def getDistance(self, bid: BidDetails, infoAKalai: float):
        return math.sqrt((1 - self.infoA.agentDifficulty) * math.pow(self.infoA.pref.get_utility(bid.bid) - infoAKalai, 2.))

    def receive_offer(self, bid: nenv.Bid, t: float):
        if not self.initialized:
            self.initializeOpponentInfo("OpponentAgent")

        self.totalHistory.add(BidDetails(bid, bid.utility, t))

        self.updateOpponentBidHistory(self.infoA, bid, t)
        self.updateOpponentModel(self.infoA, t)

    def updateOpponentModel(self, senderInfo: OpponentInfo, t: float):
        if senderInfo.agentID not in self.kalaiPointUpdate:
            self.kalaiPointUpdate[senderInfo.agentID] = 0

        if len(senderInfo.agentBidHistory.history) >= self.minimumHistorySize:
            x_data = [bid.time for bid in senderInfo.agentBidHistory.history]
            y_data = [bid.utility for bid in senderInfo.agentBidHistory.history]
            y_weights_data = [w for w in senderInfo.bidPointWeights]

            regression = Regression(senderInfo.agentBidHistory.history[0].utility)
            regression.fit(x_data, y_data, y_weights_data)

            alpha = regression.w1
            beta = regression.w2

            slopeStandardScale = math.exp(alpha) * beta * math.pow(t, beta - 1)
            slopeFromZeroToOne = math.atan(slopeStandardScale) / (math.pi / 2.)
            adjustedLeniency = slopeFromZeroToOne + slopeFromZeroToOne / self.leniencyAdjuster

            if adjustedLeniency > 1:
                adjustedLeniency = 1.

            senderInfo.leniency = adjustedLeniency
        else:
            senderInfo.leniency = -1.

        # Update the opponent model (Buyog Opponent Model) by the latest received bid
        senderInfo.opponent_model.update(senderInfo.agentBidHistory.history[-1].bid, t)

        opponentUtilitySpace = senderInfo.pref

        if len(senderInfo.agentBidHistory.history) < 2:
            return

        if self.kalaiPointUpdate[senderInfo.agentID] % 5 == 0:
            kalaiPoint = BidSpace(self.preference, opponentUtilitySpace).kalai_point.utility_a

            self.kalaiPointUpdate[senderInfo.agentID] += 1

            if kalaiPoint <= 0.4:
                kalaiPoint += self.kalaiPointCorrection
            elif kalaiPoint <= 0.7:
                kalaiPoint += self.kalaiPointCorrection / 2.

            if kalaiPoint > senderInfo.bestBids.getBestBidDetails().utility:
                senderInfo.domainCompetitiveness = kalaiPoint
            else:
                senderInfo.domainCompetitiveness = senderInfo.bestBids.getBestBidDetails().utility

            if len(senderInfo.agentBidHistory.history) >= self.minimumHistorySize:
                try:
                    domainWeight = (1 - math.pow(senderInfo.leniency, self.domainWeightController))

                    agentDifficulty = (1 - domainWeight) * senderInfo.leniency + domainWeight * senderInfo.domainCompetitiveness

                    senderInfo.agentDifficulty = agentDifficulty
                except:
                    senderInfo.agentDifficulty = senderInfo.domainCompetitiveness
            else:
                agentDifficulty = senderInfo.domainCompetitiveness

                senderInfo.agentDifficulty = agentDifficulty

    def initializeOpponentInfo(self, sender):
        self.infoA = OpponentInfo(sender, self.preference)
        self.initialized = True

    def updateOpponentBidHistory(self, opponent: OpponentInfo, bid: nenv.Bid, t: float):
        if opponent is None or bid is None:
            return

        opponent.agentBidHistory.add(BidDetails(bid, self.preference.get_utility(bid), t))

        for i, w in enumerate(opponent.bidPointWeights):
            if w > 1:
                opponent.bidPointWeights[i] -= 1

        opponent.bidPointWeights.append(self.maxWeightForBidPoint)

        if opponent.bestBid is None or self.preference.get_utility(bid) >= self.preference.get_utility(opponent.bestBid):
            opponent.bestBid = bid
            opponent.bestBids.add(BidDetails(bid, self.preference.get_utility(bid), t))
        else:
            opponent.bestBids.add(BidDetails(opponent.bestBid, self.preference.get_utility(opponent.bestBid), t))

