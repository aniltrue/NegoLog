from typing import List, Optional

import nenv
from nenv import Bid
from agents.AgentLG.OpponentBids import OpponentBids


class BidChooser:
    """
        The bidding strategy of AgentLG. It offers the bids in descending order of utility from the best bid to the
        *numPossibleBids*-th bid, and restarts from the best bid. *numPossibleBids* increases over time, depending on
        the opponent's bids.
    """

    preference: nenv.Preference                 #: My preferences
    opponentBids: OpponentBids                  #: Received bids and their statistics
    allBids: Optional[List[Bid]]                #: The bids to offer in descending order of utility
    maxLastOpponentBid: Optional[Bid]           #: The best received bid for me at the last update
    numPossibleBids: int                        #: Index of the lowest bid that can be offered
    index: int                                  #: Index of the next bid to offer
    lastTimeLeft: float                         #: The time of the last update of numPossibleBids
    minSize: int = 160000                       #: Maximum number of the bids to offer
    myBestBid: Optional[Bid]                    #: The bid with the maximum utility

    def __init__(self, preference: nenv.Preference, opponentBids: OpponentBids):
        """
            Constructor

            :param preference: My preferences
            :param opponentBids: Received bids and their statistics
        """
        self.preference = preference
        self.opponentBids = opponentBids
        self.allBids = None
        self.maxLastOpponentBid = None
        self.numPossibleBids = 0
        self.index = 0
        self.lastTimeLeft = 0.
        self.myBestBid = None

    def initBids(self):
        """
            The bids above the utility threshold between my best utility and the utility of the first received bid. The
            threshold increases while there are too many bids.

            :return: Nothing
        """
        self.myBestBid = self.preference.bids[0]

        myBestUtility = self.preference.get_utility(self.myBestBid)
        opponentFirstUtility = self.preference.get_utility(self.opponentBids.oppBids[0])
        factor = 0.75

        while True:
            threshold = myBestUtility - (myBestUtility - opponentFirstUtility) * factor

            self.allBids = [bid for bid in self.preference.bids
                            if bid.utility >= threshold and bid.utility >= self.preference.reservation_value]

            if len(self.allBids) < self.minSize:
                break

            factor *= 0.85

    def getNextBid(self, t: float) -> Bid:
        """
            The bid to offer after 0.6 of the negotiation time.

            :param t: Current negotiation time
            :return: Bid to offer
        """
        bid = self.allBids[self.index]
        self.index += 1

        if self.index > self.numPossibleBids:
            if t >= 0.9:
                if t - self.lastTimeLeft > 0.008:
                    myBestUtility = self.preference.get_utility(self.myBestBid)
                    opponentFirstUtility = self.preference.get_utility(self.opponentBids.oppBids[0])
                    averageUtility = (myBestUtility + opponentFirstUtility) / 2.

                    if self.index >= len(self.allBids):
                        self.index = len(self.allBids) - 1
                    elif self.preference.get_utility(self.allBids[self.index]) < averageUtility:
                        self.index -= 1

                        # Select the best bid for the opponent among the next bids
                        maxUtility = 0.
                        maxIndex = self.numPossibleBids

                        for i in range(self.numPossibleBids, self.index + 1):
                            utility = self.opponentBids.getOpponentBidUtility(self.allBids[i])

                            if utility > maxUtility:
                                maxUtility = utility
                                maxIndex = i

                        self.numPossibleBids = maxIndex
                    else:
                        self.index -= 1
                else:
                    self.index = 0
            else:
                self.index = 0

                # The opponent offered a better bid for me (Java throws NullPointerException without the previous bid)
                if t - self.lastTimeLeft > 0.05 and self.maxLastOpponentBid is not None and \
                        self.preference.get_utility(self.opponentBids.maxUtilityBidForMe) > \
                        self.preference.get_utility(self.maxLastOpponentBid):
                    maxOpponentUtility = 0.

                    for i in range(self.numPossibleBids + 1):
                        maxOpponentUtility = max(maxOpponentUtility,
                                                 self.opponentBids.getOpponentBidUtility(self.allBids[i]))

                    # Extend the bids until a bid at least as good for the opponent
                    for i in range(self.numPossibleBids + 1, len(self.allBids)):
                        if self.opponentBids.getOpponentBidUtility(self.allBids[i]) >= maxOpponentUtility:
                            self.numPossibleBids = i
                            break

                    self.maxLastOpponentBid = self.opponentBids.maxUtilityBidForMe
                    self.lastTimeLeft = t

        return bid

    def getNextOptimicalBid(self, t: float) -> Bid:
        """
            The bid to offer before 0.6 of the negotiation time.

            :param t: Current negotiation time
            :return: Bid to offer
        """
        if self.allBids is None:
            self.initBids()

        bid = self.allBids[self.index]
        self.index += 1

        myBestUtility = self.preference.get_utility(self.myBestBid)
        opponentFirstUtility = self.preference.get_utility(self.opponentBids.oppBids[0])
        downBond = myBestUtility - (myBestUtility - opponentFirstUtility) / 4.

        # Concede to the next utility level in each 0.1 of the negotiation time
        if t - self.lastTimeLeft > 0.1 and self.numPossibleBids < len(self.allBids) - 1 and \
                downBond <= self.preference.get_utility(self.allBids[self.numPossibleBids + 1]):
            futureUtility = self.preference.get_utility(self.allBids[self.numPossibleBids])

            self.numPossibleBids += 1

            while self.preference.get_utility(self.allBids[self.numPossibleBids]) >= futureUtility and \
                    self.numPossibleBids < len(self.allBids) - 1:
                self.numPossibleBids += 1

            self.lastTimeLeft = t

        if self.index > self.numPossibleBids:
            self.index = 0

        self.maxLastOpponentBid = self.opponentBids.maxUtilityBidForMe

        return bid

    def getMyBidsMinUtility(self) -> float:
        """
            The utility of the lowest bid that can be offered.

            :return: Minimum utility
        """
        if self.allBids is None:
            self.initBids()

        return self.preference.get_utility(self.allBids[self.numPossibleBids])

    def getMyminBidfromBids(self) -> Bid:
        """
            The lowest bid that can be offered.

            :return: The lowest bid
        """
        if self.allBids is None:
            self.initBids()

        return self.allBids[self.numPossibleBids]
