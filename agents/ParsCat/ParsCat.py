import random
from typing import Optional

import numpy as np

import nenv
from nenv import Action, Bid
from agents.NiceTitForTat.helpers.BidHistory import BidDetails, BidHistory


class ParsCatAgent(nenv.AbstractAgent):
    """
        **ParsCat**:
            ParsCat offers random bids around a piecewise time-dependent target utility between about 0.74 and 1. If the
            best received bid is better, it offers that bid instead. It accepts an offer above a piecewise
            time-dependent threshold, or an offer equal to its own bid. [Aydogan2021]_

        ANAC 2016 individual utility category runner-up.

        .. [Aydogan2021] Reyhan Aydoğan, Katsuhide Fujita, Tim Baarslag, Catholijn M. Jonker, and Takayuki Ito. ANAC 2017: Repeated multilateral negotiation league. In Advances in Auto- mated Negotiations, pages 101–115, Singapore, 2021. Springer Singapore.

    """
    t: float
    maxBid: nenv.Bid
    otherAgentsBidHistory: BidHistory
    tresh: float
    t1: float
    u2: float
    bidUtilities: np.ndarray    #: Utilities of all bids (in the order of the bids)

    @property
    def name(self) -> str:
        return "ParsCat"

    def initiate(self, opponent_name: Optional[str]):
        self.t1 = 0
        self.u2 = 1
        self.tresh = 0
        self.otherAgentsBidHistory = BidHistory()
        self.maxBid = self.preference.max_util_bid
        self.bidUtilities = np.array([bid.utility for bid in self.preference.bids])

    def receive_offer(self, bid: Bid, t: float):
        self.t = t

        self.otherAgentsBidHistory.add(BidDetails(bid.copy_without_utility(), self.preference.get_utility(bid), t))

    def act(self, t: float) -> Action:
        if len(self.otherAgentsBidHistory.history) == 0:
            return nenv.Offer(self.maxBid)

        action = nenv.Offer(self.getRandomBid())
        myBid = action.bid

        myOfferedUtil = myBid.utility
        self.t = t
        self.t1 = t

        if self.can_accept() and self.otherAgentsBidHistory.history[-1].bid == myBid:
            return self.accept_action

        otherAgentBid = self.otherAgentsBidHistory.history[-1].bid
        offeredUtilFromOpponent = self.preference.get_utility(otherAgentBid)

        if self.isAcceptable(offeredUtilFromOpponent, myOfferedUtil, t):
            return self.accept_action

        return action

    def isAcceptable(self, offeredUtilFromOtherAgent: float, myOfferedUtil: float, time: float):
        if not self.can_accept():
            return False

        if offeredUtilFromOtherAgent == myOfferedUtil:
            return True

        t = time
        Util = 1.

        if time <= .25:
            Util = 1 - t * 0.4
        elif .25 < time < .375:
            Util = .9 + (t - .25) * .4
        elif .375 < time <= .5:
            Util = .95 - (t - .375) * .4
        elif .5 < time <= .6:
            Util = .9 - (t - .5)
        elif .6 < time <= .7:
            Util = .8 + (t - .6) * 2
        elif .7 < time <= .8:
            Util = 1 - (t - .7) * 3
        elif .8 < time <= .9:
            Util = .7 + (t - .8) * 1
        elif .9 < time <= .95:
            Util = .8 - (t - .9) * 6
        elif .95 < time <= 1:
            Util = .5 + (t - .95) * 4
        else:
            Util = .8

        return offeredUtilFromOtherAgent >= Util

    def getRandomBid(self) -> nenv.Bid:
        """
            This method randomly selects a bid around the time-dependent target utility. If there is no bid in the
            window, the window is shifted down by 0.01 until a bid is found, as in the original implementation.

            :return: Selected bid
        """
        if self.t1 < .5:
            target, xxx = 1. - self.t1 / 4, .01
        elif self.t1 < .8:
            target, xxx = .9 - self.t1 / 5, .02
        elif self.t1 < .9:
            target, xxx = .7 + self.t1 / 5, .02
        elif self.t1 < .95:
            target, xxx = .8 + self.t1 / 5, .02
        elif self.t1 < 1:
            target, xxx = 1. - self.t1 / 4 - .01, .02
        else:
            target, xxx = .5, .05

        check = 0.

        while True:
            self.tresh = target - check
            window = xxx

            if self.tresh > 1:
                self.tresh, window = 1., .01
            if self.tresh <= .5:
                self.tresh, window = .49, .01

            lower_bound = max(self.tresh - window, self.preference.reservation_value)

            candidates = np.flatnonzero((self.bidUtilities >= lower_bound) & (self.bidUtilities <= self.tresh + window))

            if len(candidates) > 0:
                bid = self.preference.bids[int(random.choice(candidates))]
                break

            if self.tresh == .49:   # No bid in the lowest window (endless loop in the original)
                bid = self.preference.get_random_bid()
                break

            check += .01

        best_bid = self.otherAgentsBidHistory.getBestBidDetails().bid

        if bid.utility < self.preference.get_utility(best_bid) and self.getNumberOfParties() == 2:
            return best_bid

        return bid

    def getNumberOfParties(self):
        return 2
