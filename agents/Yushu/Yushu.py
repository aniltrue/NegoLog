import random
from typing import List, Optional

import nenv
from nenv import Action, Bid
from nenv.utils import reservation_floor


class Yushu(nenv.AbstractAgent):
    """
        **Yushu by Bo An and Victor Lesser**:
            Yushu implements a conservative concession strategy with simple heuristics. It estimates the number of
            remaining rounds from the average response time, and its minimum utility depends on the remaining rounds and
            the competitiveness of the opponent (i.e., the average utility of the received offers). It keeps the ten best
            received offers, and suggests the best of them when it is close enough to its target utility or near the
            deadline. [An2012]_

        ANAC 2010 runner-up.

        .. [An2012] An, B., Lesser, V. (2012). Yushu: A Heuristic-Based Agent for Automated Negotiating Competition. In: Ito, T., Zhang, M., Robu, V., Fatima, S., Matsuo, T. (eds) New Trends in Agent-Based Complex Automated Negotiations. Studies in Computational Intelligence, vol 383. Springer, Berlin, Heidelberg. <https://doi.org/10.1007/978-3-642-24696-8_9>
    """

    eagerness: float = 1.2                  #: Concession parameter
    myLastBid: Optional[Bid]                #: My last offered bid
    opponentHistory: List[Bid]              #: Received bids
    opponentUtis: List[float]               #: Utilities of the received bids
    bestTenBids: List[int]                  #: Indices of the ten best received bids in descending order of utility
    myHistory: List[Bid]                    #: My offered bids
    resptimes: List[float]                  #: Response times (in terms of the normalized time)
    suggestBid: Optional[Bid]               #: The received bid to suggest
    BESTBID: Bid                            #: The bid with the maximum utility
    topponentBidU: float                    #: Sum of the utilities of the received bids
    roundleft: float                        #: Estimated number of the remaining rounds
    HPOSSIBLEU: float                       #: The maximum utility
    ACCEPTABLEU: float                      #: The utility which is always acceptable
    MINIMUM_BID_UTILITY: float              #: Minimum utility to concede
    previousTime: float                     #: The time of the previous action
    random100: random.Random                #: Random object to select a suggested bid
    random200: random.Random                #: Random object to select a bid to offer

    @property
    def name(self) -> str:
        return "Yushu"

    def initiate(self, opponent_name: Optional[str]):
        self.myLastBid = None
        self.opponentHistory = []
        self.opponentUtis = []
        self.bestTenBids = []
        self.myHistory = []
        self.resptimes = []
        self.suggestBid = None
        self.topponentBidU = 0.
        self.roundleft = 0.
        self.ACCEPTABLEU = 1.
        self.MINIMUM_BID_UTILITY = 0.95
        self.previousTime = 0.

        # NOTE: Own Random object as in the original implementation. It is seeded by the global random module, which
        # the tournament seeds for each session; thus, the sessions of this agent are reproducible.
        self.random100 = random.Random(random.getrandbits(64))
        self.random200 = random.Random(random.getrandbits(64))

        self.BESTBID = self.preference.bids[0]
        self.HPOSSIBLEU = self.BESTBID.utility

    def receive_offer(self, bid: Bid, t: float):
        pass

    @reservation_floor
    def act(self, t: float) -> Action:
        self.resptimes.append(t - self.previousTime)
        self.previousTime = t

        # Yushu starts with the best bid
        if not self.can_accept():
            return self.offer(self.BESTBID)

        partnerBid = self.last_received_bids[-1]
        offeredutil = self.preference.get_utility(partnerBid)

        self.opponentHistory.append(partnerBid)
        self.opponentUtis.append(offeredutil)
        self.topponentBidU += offeredutil

        self.updateBelief(offeredutil)

        targetUtility = 1. if self.myLastBid is None else self.getTargetUtility(t)

        # Acceptance
        accept = False

        if offeredutil >= targetUtility or offeredutil >= self.ACCEPTABLEU:
            if self.suggestBid is None:
                accept = True

            if self.roundleft < 8:
                accept = True

            if self.suggestBid is not None and self.roundleft > 8 and \
                    self.preference.get_utility(self.suggestBid) <= offeredutil:
                accept = True

        if accept:
            return self.accept_action

        # Bidding
        if self.suggestBid is not None:
            nextBid = self.suggestBid
        elif targetUtility >= self.HPOSSIBLEU:
            nextBid = self.BESTBID
        else:
            nextBid = self.getNextBid(targetUtility)

        return self.offer(nextBid)

    def offer(self, bid: Bid) -> Action:
        """
            Make an offer and add it into my history.

            :param bid: Bid to offer
            :return: Offer
        """
        self.myLastBid = bid
        self.myHistory.append(bid)

        return nenv.Offer(bid)

    def getTargetUtility(self, t: float) -> float:
        """
            Calculate the target utility, and update the suggested bid.

            :param t: Current negotiation time
            :return: Target utility
        """
        averageResponseTime = max(self.averResT(), self.averLastTResT(3))
        timeLeft = 1. - t

        self.roundleft = timeLeft / averageResponseTime if averageResponseTime > 0 else float('inf')

        # Minimum utility depending on the remaining rounds
        if self.roundleft > 6.7:
            self.MINIMUM_BID_UTILITY = 0.93 * self.HPOSSIBLEU
        elif self.roundleft > 5:
            self.MINIMUM_BID_UTILITY = 0.9 * self.HPOSSIBLEU
        elif timeLeft > 3 * averageResponseTime:
            self.MINIMUM_BID_UTILITY = 0.86 * self.HPOSSIBLEU
        elif timeLeft > 2.3 * averageResponseTime:
            self.MINIMUM_BID_UTILITY = 0.8 * self.HPOSSIBLEU
        else:
            self.MINIMUM_BID_UTILITY = 0.6 * self.HPOSSIBLEU

        if timeLeft < 15 * averageResponseTime:
            self.ACCEPTABLEU = 0.92 * self.HPOSSIBLEU
        else:
            self.ACCEPTABLEU = 0.96 * self.HPOSSIBLEU

        # Competitiveness of the opponent
        averageOpponentUtility = self.topponentBidU / len(self.opponentHistory) if len(self.opponentHistory) > 0 else 0.
        competitiveness = max(0.3, averageOpponentUtility)

        concessionRounds = 20 + (1 - competitiveness) / 0.1 * 20

        if timeLeft < concessionRounds * averageResponseTime and len(self.opponentHistory) > 3 and \
                competitiveness < 0.75:
            self.MINIMUM_BID_UTILITY -= (0.75 - competitiveness) / 2.5

        self.MINIMUM_BID_UTILITY = max(0.5, self.MINIMUM_BID_UTILITY)
        self.MINIMUM_BID_UTILITY *= min(0.75, competitiveness) / 3 + 0.75
        self.MINIMUM_BID_UTILITY = max(self.MINIMUM_BID_UTILITY, competitiveness)

        targetuti = self.HPOSSIBLEU - (self.HPOSSIBLEU - self.MINIMUM_BID_UTILITY) * (t ** self.eagerness)

        # Suggest the best received bid in the last round
        if timeLeft < 1.6 * averageResponseTime:
            self.suggestBid = self.opponentHistory[self.bestTenBids[0]]

            return targetuti

        bestOpponentUtility = self.opponentUtis[self.bestTenBids[0]]

        if timeLeft > 50 * averageResponseTime:
            targetuti = max(targetuti, bestOpponentUtility * 1.001)

        nearDeadline = timeLeft < 10 * averageResponseTime and bestOpponentUtility > targetuti * 0.95

        if nearDeadline or bestOpponentUtility >= targetuti:
            newtargetuti = targetuti

            if nearDeadline:
                newtargetuti = targetuti * 0.95

            # Whether the best received bid is offered in my last 4 offers
            offered = self.opponentHistory[self.bestTenBids[0]] in self.myHistory[-min(len(self.myHistory), 4):]

            if offered:
                candidates = [index for index in self.bestTenBids if self.opponentUtis[index] >= newtargetuti]

                self.suggestBid = self.opponentHistory[candidates[int(self.random100.random() * len(candidates))]]
            else:
                self.suggestBid = self.opponentHistory[self.bestTenBids[0]]

            targetuti = newtargetuti

        return targetuti

    def getNextBid(self, targetUtility: float) -> Bid:
        """
            Find the closest bid above the target utility. After 10 offers, it randomly selects a bid in the target
            utility range instead.

            :param targetUtility: Target utility
            :return: Bid to offer
        """
        if self.roundleft > 30:
            lowerBound = max(self.opponentUtis[self.bestTenBids[0]], targetUtility)
        else:
            lowerBound = 0.96 * targetUtility

        # The bids in the target utility range (the bids are sorted in descending order of utility)
        candidates = [bid for bid in self.preference.get_bids_at_range(lowerBound, 1.08 * targetUtility)
                      if lowerBound < bid.utility < 1.08 * targetUtility]

        # The closest bid above the target utility
        nextBid = min([bid for bid in self.preference.get_bids_at_range(targetUtility, 1.)
                       if bid.utility > targetUtility], key=lambda bid: bid.utility)

        if len(self.myHistory) > 10:
            candidates.append(nextBid)
            nextBid = candidates[int(self.random200.random() * len(candidates))]

        return nextBid

    def updateBelief(self, utility: float):
        """
            Insert the last received bid into the ten best received bids.

            :param utility: Utility of the last received bid
            :return: Nothing
        """
        index = len(self.opponentHistory) - 1

        if len(self.bestTenBids) == 0:
            self.bestTenBids.append(index)
        elif utility > self.opponentUtis[self.bestTenBids[0]]:
            self.bestTenBids.insert(0, index)
        elif utility <= self.opponentUtis[self.bestTenBids[-1]]:
            self.bestTenBids.append(index)
        else:
            for i in range(1, len(self.bestTenBids)):
                if self.opponentUtis[self.bestTenBids[i - 1]] >= utility > self.opponentUtis[self.bestTenBids[i]]:
                    self.bestTenBids.insert(i, index)
                    break

        if len(self.bestTenBids) > 10:
            self.bestTenBids.pop()

    def averResT(self) -> float:
        """
            Average response time.

            :return: Average response time
        """
        if len(self.resptimes) == 0:
            return 0.

        return sum(self.resptimes) / len(self.resptimes)

    def averLastTResT(self, length: int) -> float:
        """
            Average of the last response times.

            :param length: Number of the last response times
            :return: Average response time
        """
        if len(self.resptimes) < length:
            return 0.

        return sum(self.resptimes[-length:]) / length
