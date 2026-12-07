import math
import random
from typing import Dict, Optional

import nenv
from nenv import Action, Bid
from nenv.utils import reservation_floor


class AgentK(nenv.AbstractAgent):
    """
        **AgentK by Shogo Kawaguchi**:
            AgentK estimates the maximum utility that the opponent will offer from the mean and the deviation of the
            utilities of the received offers. It compromises towards this estimated maximum utility by the end of the
            negotiation, and it limits its concession when the opponent is not cooperative. The acceptance is
            probabilistic. If the opponent has already offered bids above its target utility, it offers one of them;
            otherwise, it searches a random bid above its bidding target. [Kawaguchi2012]_

        ANAC 2010 winner.

        .. [Kawaguchi2012] Kawaguchi, S., Fujita, K., Ito, T. (2012). AgentK: Compromising Strategy Based on Estimated Maximum Utility for Automated Negotiating Agents. In: Ito, T., Zhang, M., Robu, V., Fatima, S., Matsuo, T. (eds) New Trends in Agent-Based Complex Automated Negotiations. Studies in Computational Intelligence, vol 383. Springer, Berlin, Heidelberg. <https://doi.org/10.1007/978-3-642-24696-8_8>
    """

    offeredBidMap: Dict[Bid, float]     #: The received bids and their utilities
    target: float                       #: Target utility to accept
    bidTarget: float                    #: Target utility to offer
    sum: float                          #: Sum of the utilities of the received offers
    sum2: float                         #: Sum of the squared utilities of the received offers
    rounds: int                         #: Number of the received offers
    tremor: float = 2.                  #: Range of the random change in the concession for bidding
    random100: random.Random            #: Random object for the acceptance
    random200: random.Random            #: Random object to select a received bid
    random300: random.Random            #: Random object to search a bid
    random400: random.Random            #: Random object for the concession of bidding

    @property
    def name(self) -> str:
        return "AgentK"

    def initiate(self, opponent_name: Optional[str]):
        self.offeredBidMap = {}
        self.target = 1.
        self.bidTarget = 1.
        self.sum = 0.
        self.sum2 = 0.
        self.rounds = 0

        # NOTE: Own Random object as in the original implementation. It is seeded by the global random module, which
        # the tournament seeds for each session; thus, the sessions of this agent are reproducible.
        self.random100 = random.Random(random.getrandbits(64))
        self.random200 = random.Random(random.getrandbits(64))
        self.random300 = random.Random(random.getrandbits(64))
        self.random400 = random.Random(random.getrandbits(64))

    def receive_offer(self, bid: Bid, t: float):
        pass

    @reservation_floor
    def act(self, t: float) -> Action:
        # AgentK starts with a bid
        if not self.can_accept():
            return self.selectBid()

        # Accept with the probability
        p = self.acceptProbability(self.last_received_bids[-1], t)

        if p > self.random100.random():
            return self.accept_action

        return self.selectBid()

    def selectBid(self) -> Action:
        """
            Select a bid to offer. If there are received bids above the target utility, it offers one of them randomly.
            Otherwise, it searches a random bid above the bidding target. The bidding target decreases by 0.01 after
            each 500 failed attempts.

            :return: Offer
        """
        candidates = [bid for bid, utility in self.offeredBidMap.items() if utility > self.target]

        if len(candidates) > 0:
            return nenv.Offer(candidates[math.floor(self.random200.random() * len(candidates))])

        nextBid = None
        searchUtil = 0.
        loop = 0

        while searchUtil < self.bidTarget:
            if loop > 500:
                self.bidTarget -= 0.01
                loop = 0

            nextBid = self.searchBid()
            searchUtil = self.preference.get_utility(nextBid)
            loop += 1

        return nenv.Offer(nextBid)

    def searchBid(self) -> Bid:
        """
            Random bid. Selecting each issue value uniformly is equivalent to selecting a bid uniformly.

            :return: Random bid
        """
        return self.random300.choice(self.preference.bids)

    def acceptProbability(self, offeredBid: Bid, t: float) -> float:
        """
            Update the statistics of the received offers and the target utilities, then calculate the acceptance
            probability of the received offer.

            :param offeredBid: Received bid
            :param t: Current negotiation time
            :return: Acceptance probability
        """
        offeredUtility = self.preference.get_utility(offeredBid)

        self.offeredBidMap[offeredBid] = offeredUtility

        self.sum += offeredUtility
        self.sum2 += offeredUtility * offeredUtility
        self.rounds += 1

        # Statistics of the received offers (the deviation of a uniform distribution)
        mean = self.sum / self.rounds
        variance = (self.sum2 / self.rounds) - (mean * mean)
        deviation = math.sqrt(variance * 12) if variance > 0 else 0.

        time = t
        cubicTime = time * time * time

        offeredUtility = min(offeredUtility, 1.)

        # Estimated maximum utility that the opponent will offer
        estimateMax = mean + ((1 - mean) * deviation)

        alpha = 1 + self.tremor + (10 * mean) - (2 * self.tremor * mean)
        beta = alpha + (self.random400.random() * self.tremor) - (self.tremor / 2)

        preTarget = 1 - (math.pow(time, alpha) * (1 - estimateMax))
        preTarget2 = 1 - (math.pow(time, beta) * (1 - estimateMax))

        # Java gives Infinity or NaN when the denominator is zero, and both become 2
        ratio = (deviation + 0.1) / (1 - preTarget) if preTarget != 1 else 2.
        ratio = min(ratio, 2.)

        ratio2 = (deviation + 0.1) / (1 - preTarget2) if preTarget2 != 1 else 2.
        ratio2 = min(ratio2, 2.)

        self.target = ratio * preTarget + 1 - ratio
        self.bidTarget = ratio2 * preTarget2 + 1 - ratio2

        # Approach to the estimated maximum utility
        m = cubicTime * -300 + 400

        if self.target > estimateMax:
            r = self.target - estimateMax
            f = min(1 / (r * r), m)
            app = r * f / m
            self.target = self.target - app
        else:
            self.target = estimateMax

        if self.bidTarget > estimateMax:
            r = self.bidTarget - estimateMax
            f = min(1 / (r * r), m)
            app = r * f / m
            self.bidTarget = self.bidTarget - app
        else:
            self.bidTarget = estimateMax

        # Acceptance probability
        utilityEvaluation = offeredUtility - estimateMax
        satisfy = offeredUtility - self.target

        p = (math.pow(time, alpha) / 5) + utilityEvaluation + satisfy

        if p < 0.1:
            p = 0.

        return p
