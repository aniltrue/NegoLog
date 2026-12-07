import math
import random
from typing import Dict, List, Optional

import nenv
from nenv.BidSpace import BidSpace
from agents.AgentBuyog.Regression import Regression
from agents.AgentBuyog.OpponentInfo import OpponentInfo
from agents.NiceTitForTat.helpers.BidHistory import BidHistory, BidDetails


class AgentBuyog(nenv.AbstractAgent):
    """
        **AgentBuyog**:
            AgentBuyog estimates the concession of the opponent via a regression on the opponent's best offers so far,
            and the opponent's preferences via the Buyog opponent model. It concedes over time towards a minimum utility
            depending on the opponent's leniency and the estimated Kalai point, and offers the bid closest to the best
            bid of the opponent above its threshold. [Fujita2017]_ [Sosale2017]_

        ANAC 2015 individual utility category finalist.

        **Note**: The original agent was developed for multilateral negotiations with two opponents: it concedes to
        the opponent with the lowest difficulty, prefers the bids offered by both opponents, and offers the bid closest
        to the best bids of both opponents. This logic is kept for *NUMBER_OF_OPPONENTS* opponents, where the sender of
        each offer is given to *receive_message*. NegoLog sessions are bilateral, i.e., *NUMBER_OF_OPPONENTS = 1*; then,
        the agent models a single opponent. (Run bilaterally in Genius, the original handles the same opponent as two
        opponents and only models the first one, so it never leaves its initial random bidding.)

        **Note**: The Kalai point and the difficulty of the opponent are updated at every *KALAI_UPDATE_INTERVAL*
        offers of the opponent, instead of every offer in the original, since the calculation of the Kalai point is
        expensive in large domains. The original ends the negotiation if its threshold is below its reservation value
        under a discount factor; NegoLog has no discount factor.

        .. [Fujita2017] Fujita, K., Aydoğan, R., Baarslag, T., Hindriks, K., Ito, T., Jonker, C. (2017). The Sixth Automated Negotiating Agents Competition (ANAC 2015). In: Fujita, K., et al. Modern Approaches to Agent-based Complex Automated Negotiation. Studies in Computational Intelligence, vol 674. Springer, Cham. https://doi.org/10.1007/978-3-319-51563-2_9
        .. [Sosale2017] Sosale, B., Satish, S., An, B. (2017). Agent Buyog: A Negotiation Strategy for Tri-Party Multi Issue Negotiation. In: Fujita, K., et al. Modern Approaches to Agent-based Complex Automated Negotiation. Studies in Computational Intelligence, vol 674. Springer, Cham. https://doi.org/10.1007/978-3-319-51563-2_14
    """
    NUMBER_OF_OPPONENTS: int = 1                #: Number of opponents (2 in the original; 1 in bilateral NegoLog sessions)
    KALAI_UPDATE_INTERVAL: int = 5              #: The Kalai point is updated at every given number of offers (1 in the original)
    BILATERAL_SENDER: str = "OpponentAgent"     #: The ID of the opponent in bilateral sessions

    alphaDefault: float                         #: Initial estimate of the first parameter of the regression
    betaDefault: float                          #: Initial estimate of the second parameter of the regression
    minimumHistorySize: int                     #: Minimum number of offers of an opponent for the regression
    maxWeightForBidPoint: int                   #: Weight of the data points of the regression
    leniencyAdjuster: float                     #: Adjustment of the leniency
    domainWeightController: float               #: Weight of the domain competitiveness in the difficulty
    timeConcessionController: float             #: Concession exponent over time
    lastSecondConcessionFactor: float           #: Factor of the threshold in the last rounds
    kalaiPointCorrection: float                 #: Correction of a low estimated Kalai point
    opponents: Dict[str, OpponentInfo]          #: The information about each opponent (infoA, infoB in the original)
    myBidHistory: BidHistory                    #: Own offers
    AandBscommonBids: BidHistory                #: The bids offered by all opponents
    totalHistory: BidHistory                    #: All offers in the negotiation
    initialized: bool                           #: Whether all opponents are known
    numberOfRounds: int                         #: Number of rounds so far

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
        self.opponents = {}
        self.totalHistory = BidHistory()
        self.myBidHistory = BidHistory()
        self.AandBscommonBids = BidHistory()
        self.initialized = False
        self.numberOfRounds = 0

    @property
    def name(self) -> str:
        return "AgentBuyog"

    @property
    def infoA(self) -> Optional[OpponentInfo]:
        """
            The information about the first opponent (the only opponent in bilateral sessions)

            :return: OpponentInfo of the first opponent, or *None* before its first offer
        """
        return next(iter(self.opponents.values()), None)

    def act(self, t: float) -> nenv.Action:
        self.numberOfRounds += 1

        timePerRound = t / self.numberOfRounds
        remainingRounds = (1 - t) / (timePerRound + 1e-10)

        minimumPoint = 1. * 0.7 + self.preference.reservation_value * 0.3

        bestAgreeableBidSoFar = None
        bestAgreeableBidsUtility = 0.
        mostRecentBidsUtility = 0.

        if len(self.AandBscommonBids.history) > 0:
            bestAgreeableBidSoFar = self.AandBscommonBids.getBestBidDetails()
            bestAgreeableBidsUtility = bestAgreeableBidSoFar.utility

        if len(self.totalHistory.history) > 0:
            mostRecentBidsUtility = self.totalHistory.history[-1].utility

        if self.allDifficultiesKnown():
            # The opponent with the lowest difficulty (the first one in a tie)
            difficultAgent = min(self.opponents.values(), key=lambda info: info.agentDifficulty)

            minimumPoint = 1 * difficultAgent.agentDifficulty

        acceptanceThreshold = minimumPoint + (1 - minimumPoint) * (1 - math.pow(t, self.timeConcessionController))

        if remainingRounds <= 3:
            acceptanceThreshold = acceptanceThreshold * self.lastSecondConcessionFactor

        if acceptanceThreshold < self.preference.reservation_value:
            acceptanceThreshold = self.preference.reservation_value

        if self.can_accept() and mostRecentBidsUtility >= acceptanceThreshold and \
                mostRecentBidsUtility >= bestAgreeableBidsUtility and remainingRounds <= 3:
            return self.accept_action

        if bestAgreeableBidsUtility > acceptanceThreshold:
            bestBid = bestAgreeableBidSoFar
        else:
            bidsInWindow = [BidDetails(bid, bid.utility, t)
                            for bid in self.preference.get_bids_at(acceptanceThreshold, 0., 1.)]
            bestBid = self.getBestBidFromList(bidsInWindow)

        if self.can_accept() and mostRecentBidsUtility >= acceptanceThreshold and \
                mostRecentBidsUtility >= bestAgreeableBidsUtility and mostRecentBidsUtility >= bestBid.utility:
            return self.accept_action

        self.totalHistory.add(bestBid)

        return nenv.Offer(bestBid.bid)

    def allDifficultiesKnown(self) -> bool:
        """
            Whether all opponents are known and their difficulties are estimated

            :return: Whether the difficulties of all opponents are known
        """
        return len(self.opponents) == self.NUMBER_OF_OPPONENTS and \
            all(info.agentDifficulty is not None for info in self.opponents.values())

    def getBestBidFromList(self, bidsInWindow: List[BidDetails]) -> BidDetails:
        """
            Select a random bid until the difficulties of all opponents are known; then, the closest bid to the Kalai
            targets of the opponents

            :param bidsInWindow: The bids above the threshold
            :return: Selected bid
        """
        if not self.allDifficultiesKnown():
            return random.choice(bidsInWindow)

        return self.findNearestBidToKalai(bidsInWindow, [1.] * len(self.opponents))

    def findNearestBidToKalai(self, bidsInWindow: List[BidDetails], kalaiPoints: List[float]) -> BidDetails:
        """
            Find the closest bid to the given utilities of the opponents (the first one in a tie)

            :param bidsInWindow: The candidate bids
            :param kalaiPoints: The target utility of each opponent (1 for each opponent in the original)
            :return: The closest bid
        """
        nearestBid: BidDetails = bidsInWindow[0]
        shortestDistance: float = self.getDistance(nearestBid, kalaiPoints)

        for bid in bidsInWindow:
            bidDistance = self.getDistance(bid, kalaiPoints)

            if bidDistance < shortestDistance:
                shortestDistance = bidDistance
                nearestBid = bid

        return nearestBid

    def getDistance(self, bid: BidDetails, kalaiPoints: List[float]) -> float:
        """
            The distance of the estimated utilities of the opponents to their targets, weighted by their easiness
            (i.e., one minus the difficulty)

            :param bid: The bid
            :param kalaiPoints: The target utility of each opponent
            :return: The distance
        """
        return math.sqrt(sum((1 - info.agentDifficulty) * math.pow(info.pref.get_utility(bid.bid) - kalai, 2.)
                             for info, kalai in zip(self.opponents.values(), kalaiPoints)))

    def receive_offer(self, bid: nenv.Bid, t: float):
        self.receive_message(self.BILATERAL_SENDER, bid, t)

    def receive_message(self, sender: str, bid: nenv.Bid, t: float):
        """
            Process an offer (or the accepted bid) of an opponent, as *receiveMessage* in the original.

            :param sender: The ID of the opponent
            :param bid: The offered (or accepted) bid
            :param t: Negotiation time
            :return: Nothing
        """
        if not self.initialized:
            self.initializeOpponentInfo(sender)

        self.totalHistory.add(BidDetails(bid, bid.utility, t))

        senderInfo = self.opponents.get(sender)

        self.updateOpponentBidHistory(senderInfo, bid, t)
        self.updateCommonBids(sender, bid)
        self.updateOpponentModel(senderInfo, t)

    def updateCommonBids(self, sender: str, bid: nenv.Bid):
        """
            Add the bid into the common bids if all other opponents have offered it

            :param sender: The ID of the opponent which offered the bid
            :param bid: The offered bid
            :return: Nothing
        """
        others = [info for agentID, info in self.opponents.items() if agentID != sender]

        if len(others) == 0:
            return

        if all(info.containsBid(bid) for info in others):
            self.AandBscommonBids.add(BidDetails(bid, bid.utility))

    def updateOpponentModel(self, senderInfo: Optional[OpponentInfo], t: float):
        """
            Update the opponent model, and the domain competitiveness and the difficulty of the opponent

            :param senderInfo: The information about the opponent
            :param t: Negotiation time
            :return: Nothing
        """
        if senderInfo is None:
            return

        # Update the opponent model (Buyog Opponent Model) by the latest bid
        senderInfo.opponent_model.update(senderInfo.agentBidHistory.history[-1].bid, t)

        if len(senderInfo.agentBidHistory.history) < 2:
            return

        # The Kalai point is updated at every KALAI_UPDATE_INTERVAL offers, starting from the second offer
        if (len(senderInfo.agentBidHistory.history) - 2) % self.KALAI_UPDATE_INTERVAL != 0:
            return

        senderInfo.leniency = self.estimateLeniency(senderInfo, t)

        kalaiPoint = BidSpace(self.preference, senderInfo.pref).kalai_point.utility_a

        if kalaiPoint <= 0.4:
            kalaiPoint += self.kalaiPointCorrection
        elif kalaiPoint <= 0.7:
            kalaiPoint += self.kalaiPointCorrection / 2.

        bestUtility = senderInfo.bestBids.getBestBidDetails().utility

        senderInfo.domainCompetitiveness = kalaiPoint if kalaiPoint > bestUtility else bestUtility

        if len(senderInfo.agentBidHistory.history) >= self.minimumHistorySize:
            try:
                domainWeight = 1 - math.pow(senderInfo.leniency, self.domainWeightController)

                senderInfo.agentDifficulty = (1 - domainWeight) * senderInfo.leniency + \
                    domainWeight * senderInfo.domainCompetitiveness
            except ValueError:  # A negative leniency (NaN in the original, which breaks its threshold)
                senderInfo.agentDifficulty = senderInfo.domainCompetitiveness
        else:
            senderInfo.agentDifficulty = senderInfo.domainCompetitiveness

    def estimateLeniency(self, senderInfo: OpponentInfo, t: float) -> float:
        """
            Estimate the leniency of the opponent from the slope of its concession, which is fitted on its offers.
            Before *minimumHistorySize* offers, the leniency is -1.

            :param senderInfo: The information about the opponent
            :param t: Negotiation time
            :return: The leniency of the opponent
        """
        if len(senderInfo.agentBidHistory.history) < self.minimumHistorySize:
            return -1.

        regression = Regression(senderInfo.agentBidHistory.history[0].utility)
        regression.fit([bid.time for bid in senderInfo.agentBidHistory.history],
                       [bid.utility for bid in senderInfo.agentBidHistory.history],
                       senderInfo.bidPointWeights)

        slopeStandardScale = math.exp(regression.w1) * regression.w2 * math.pow(t, regression.w2 - 1)
        slopeFromZeroToOne = math.atan(slopeStandardScale) / (math.pi / 2.)
        adjustedLeniency = slopeFromZeroToOne + slopeFromZeroToOne / self.leniencyAdjuster

        return min(adjustedLeniency, 1.)

    def initializeOpponentInfo(self, sender: str):
        """
            Create the information about a new opponent

            :param sender: The ID of the opponent
            :return: Nothing
        """
        if sender not in self.opponents:
            self.opponents[sender] = OpponentInfo(sender, self.preference)

        self.initialized = len(self.opponents) == self.NUMBER_OF_OPPONENTS

    def updateOpponentBidHistory(self, opponent: Optional[OpponentInfo], bid: nenv.Bid, t: float):
        """
            Add the offer into the offers and the best offers of the opponent

            :param opponent: The information about the opponent
            :param bid: The offered bid
            :param t: Negotiation time
            :return: Nothing
        """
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
