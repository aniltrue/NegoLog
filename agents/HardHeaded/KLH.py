import math
import random
from typing import Tuple, List, Optional

import nenv
from agents.HardHeaded.BidHistory import BidHistory
from agents.HardHeaded.BidSelector import BidSelector
from opponent_models import ClassicFrequencyOpponentModel


class HardHeaded(nenv.AbstractAgent):
    """
        **HardHeaded agent by Thijs van Krimpen**:
            As the name implies, the agent is hardheaded, it will not concede until the very end. Using a concession
            function, it generates bids in a monotonic way, which resets to a random value after the dynamic concession
            limit is reached. In practice, this means that most of the time the agent will cycle through the same range
            of bids. Since the preferences of the opponent are not known, the agent tries to learn the opponent’s
            preference profile. It chooses bids which it thinks are optimal for the opponent in case there are
            equivalent bids for itself. [Krimpen2013]_

        ANAC 2011 individual utility winner.

        .. [Krimpen2013] van Krimpen, T., Looije, D., Hajizadeh, S. (2013). HardHeaded. In: Ito, T., Zhang, M., Robu, V., Matsuo, T. (eds) Complex Automated Negotiations: Theories, Models, and Software Competitions. Studies in Computational Intelligence, vol 435. Springer, Berlin, Heidelberg. <https://doi.org/10.1007/978-3-642-30737-9_17>
    """

    bidHistory: BidHistory                                              #: BidHistory object to hold the agent history
    BSelector: BidSelector                                              #: BidSelector object
    MINIMUM_BID_UTILITY: float                                          #: Minimum bid utility to offer
    TOP_SELECTED_BIDS: int = 4                                          #: Maximum number of selected bids
    UTILITY_TOLERANCE: float = 0.01                                     #: Utility tolerance
    Ka: float                                                           #: Parameter to calculate concession step
    e: float                                                            #: Parameter to calculate concession step
    discountF: float                                                    #: Discount factor
    lowestYetUtility: float                                             #: Lowest utility that the agent made yet

    offerQueue: List[Tuple[float, nenv.Bid]]                            #: Offer queue
    opponentLastBid: Optional[nenv.Bid]                                 #: Last received bid
    firstRound: bool                                                    #: If it is first round, or not

    opponent_model: ClassicFrequencyOpponentModel                      #: Frequency-based opponent model of HardHeaded

    maxUtil: float                                                      #: Maximum possible utility in that domain
    minUtil: float                                                      #: Minimum utility to offer

    opponentbestbid: Optional[nenv.Bid]                                 #: Highest received bid
    opponentbestentry: Tuple[float, nenv.Bid]                           #: Entry of highest received bid

    random100: random.Random                                            #: Random object
    random200: random.Random                                            #: Random object
    round: int                                                          #: Current negotiation round

    def initiate(self, opponent_name: Optional[str]):
        # Default parameters and objects
        self.BSelector = BidSelector(self.preference)
        self.bidHistory = BidHistory(self.preference)
        self.MINIMUM_BID_UTILITY = 0.585

        # Update minimum bid utility depending on the reservation value (before minUtil copies it)
        self.MINIMUM_BID_UTILITY = max(self.MINIMUM_BID_UTILITY, self.preference.reservation_value)

        self.Ka = 0.05
        self.e = 0.05
        self.discountF = 1.
        self.lowestYetUtility = 1.
        self.round = 0

        self.offerQueue = []
        self.opponentLastBid = None
        self.opponentbestbid = None
        self.firstRound = True
        self.minUtil = self.MINIMUM_BID_UTILITY
        self.maxUtil = 1.

        # Highest bid for me
        keys = list(self.BSelector.BidList.keys())
        keys.sort()

        highestBid = self.BSelector.BidList[keys[-1]]

        self.maxUtil = self.preference.get_utility(highestBid)

        # Random objects
        # NOTE: Own Random object as in the original implementation. It is seeded by the global random module, which
        # the tournament seeds for each session; thus, the sessions of this agent are reproducible.
        self.random100 = random.Random(random.getrandbits(64))
        self.random200 = random.Random(random.getrandbits(64))

        # Initiate the opponent model (Classic Frequency Opponent Model is the learner of HardHeaded)
        self.opponent_model = ClassicFrequencyOpponentModel(self.preference)

    @property
    def name(self) -> str:
        return "HardHeaded"

    def floorEntry(self, d: dict, target_key: float) -> tuple:
        """
            It returns a key-value mapping associated with the greatest key less than or equal to the given key.

            :param d: Dictionary
            :param target_key: Target key
            :return: key-value pair
        """
        all_keys = list(d.keys())
        all_keys.sort(reverse=True)

        for i, key in enumerate(all_keys):
            if key <= target_key:
                return key, d[key]

        return all_keys[-1], d[all_keys[-1]]

    def lowerEntry(self, d: dict, target_key: float) -> tuple:
        """
            It returns a key-value mapping associated with the greatest key strictly less than the given key.

            :param d: Dictionary
            :param target_key: Target key
            :return: key-value pair
        """
        all_keys = list(d.keys())
        all_keys.sort(reverse=True)

        for i, key in enumerate(all_keys):
            if key < target_key:
                return key, d[key]

        return all_keys[-1], d[all_keys[-1]]

    def receive_offer(self, bid: nenv.Bid, t: float):
        opbestvalue: float

        # Update the opponent model
        self.opponentLastBid = bid.copy()
        self.opponent_model.update(bid, t)

        # Update the highest received bid
        if self.opponentbestbid is None:
            self.opponentbestbid = bid.copy()
        elif self.preference.get_utility(bid) > self.preference.get_utility(self.opponentbestbid):
            self.opponentbestbid = bid.copy()

        # Update opponent best entry
        opbestvalue = self.floorEntry(self.BSelector.BidList, self.preference.get_utility(self.opponentbestbid))[0]

        try_counter = 0

        # Try to find the entry
        while self.floorEntry(self.BSelector.BidList, opbestvalue)[1] != self.opponentbestbid and try_counter < 1000:
            opbestvalue = self.lowerEntry(self.BSelector.BidList, opbestvalue)[0]
            try_counter += 1

        self.opponentbestentry = self.floorEntry(self.BSelector.BidList, opbestvalue)

    def get_p(self, t: float) -> float:
        """
            This function calculates the concession amount based on remaining time, initial parameters, and, the
            discount factor.

            :param t: Current negotiation time
            :return: Concession step
        """
        time = t
        Fa: float = 0.
        p = 1.
        step_point = self.discountF
        tempMax = self.maxUtil
        tempMin = self.minUtil
        tempE = self.e
        ignoreDiscountThreshold = 0.9

        if step_point >= ignoreDiscountThreshold:
            Fa = self.Ka + (1 - self.Ka) * math.pow(time / step_point, 1. / self.e)
            p = self.minUtil + (1 - Fa) * (self.maxUtil - self.minUtil)
        elif time <= step_point:
            tempE = self.e / step_point
            Fa = self.Ka + (1 - self.Ka) * math.pow(time / step_point, 1. / tempE)
            tempMin += abs(tempMax - tempMin) * step_point
            p = tempMin + (1 - Fa) * (tempMax - tempMin)
        else:
            tempE = 30.
            Fa = (self.Ka + (1 - self.Ka) * math.pow((time - step_point) / (1 - step_point), 1. / tempE))
            tempMax = tempMin + abs(tempMax - tempMin) * step_point
            p = tempMin + (1 - Fa) * (tempMax - tempMin)

        return p

    def act(self, t: float) -> nenv.Action:
        """
        This is the main strategy of that determines the behavior of the agent. It uses a concession function that in
        accord with remaining time decides which bids should be offered. Also using the learned opponent utility, it
        tries to offer more acceptable bids.
        """
        self.round += 1

        newBid: Tuple[float, nenv.Bid]
        newAction = None
        p = self.get_p(t)

        if self.firstRound:
            # In the first round, offer the highest bid
            self.firstRound = not self.firstRound
            keys = list(self.BSelector.BidList.keys())
            keys.sort()

            newBid = (keys[-1], self.BSelector.BidList[keys[-1]])

            self.offerQueue.append(newBid)
        elif len(self.offerQueue) == 0 or self.offerQueue is None:
            # If the offers queue has yet bids to be offered, skip this.
            # Otherwise, select some new bids to be offered.
            self.offerQueue = []
            newBids = {}
            newBid = self.lowerEntry(self.BSelector.BidList, self.bidHistory.myBids[-1][0])
            newBids[newBid[0]] = newBid[1]

            if newBid[0] < p:
                indexer = len(self.bidHistory.myBids)
                indexer = int(math.floor(indexer * self.random100.random()))
                del newBids[newBid[0]]

                newBids[self.bidHistory.myBids[indexer][0]] = self.bidHistory.myBids[indexer][1]

            firstUtil = newBid[0]

            addBid = self.lowerEntry(self.BSelector.BidList, firstUtil)

            addUtil = addBid[0]
            count = 0

            while firstUtil - addUtil < self.UTILITY_TOLERANCE and addUtil >= p:
                newBids[addUtil] = addBid[1]
                addBid = self.lowerEntry(self.BSelector.BidList, addUtil)
                addUtil = addBid[0]
                count += 1

            # Adding selected bids to offering queue
            if len(newBids) <= self.TOP_SELECTED_BIDS:
                self.offerQueue.extend(sorted(newBids.items()))  # Ascending order, as in the original (TreeMap)
            else:
                addedSofar = 0
                bestBid = None

                while addedSofar <= self.TOP_SELECTED_BIDS:
                    keys = list(newBids.keys())
                    keys.sort()

                    bestBid = (keys[-1], newBids[keys[-1]])

                    # Select the best bid from the new bid list by considering estimated opponent utility.
                    for e in newBids:
                        if self.opponent_model.preference.get_utility(newBids[e]) > self.opponent_model.preference.get_utility(bestBid[1]):
                            bestBid = (e, newBids[e])

                    self.offerQueue.append(bestBid)
                    del newBids[bestBid[0]]
                    addedSofar += 1

            # If opponentbest entry is better for us then the offer queue
            # Then replace the top entry
            if self.offerQueue[0][0] < self.opponentbestentry[0]:
                self.offerQueue.insert(0, self.opponentbestentry)

        # If no bids are selected there must be a problem
        if len(self.offerQueue) == 0 or self.offerQueue is None:
            self.offerQueue = []

            bestBid1 = self.preference.get_random_bid()

            if self.opponentLastBid is not None and self.can_accept() and self.preference.get_utility(bestBid1) <= self.preference.get_utility(self.opponentLastBid):
                return self.accept_action
            elif self.can_accept() and bestBid1 is None:
                newAction = self.accept_action
            else:
                newAction = nenv.Offer(bestBid1)

                # Update lowestYetUtility
                if self.preference.get_utility(bestBid1) < self.lowestYetUtility:
                    self.lowestYetUtility = self.preference.get_utility(bestBid1)

        # If opponent's suggested bid is better than the one we just, accept it
        if self.opponentLastBid is not None and self.can_accept() and (self.preference.get_utility(self.opponentLastBid) > self.lowestYetUtility or self.preference.get_utility(self.offerQueue[0][1]) <= self.preference.get_utility(self.opponentLastBid)):
            return self.accept_action
        else:         # else offer a new bid
            offer = self.offerQueue.pop(0)

            self.bidHistory.myBids.append(offer)

            if offer[0] < self.lowestYetUtility:
                self.lowestYetUtility = self.preference.get_utility(offer[1])

            newAction = nenv.Offer(offer[1])

        return newAction
