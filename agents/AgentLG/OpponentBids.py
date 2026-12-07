from typing import Dict, List, Optional

import nenv
from nenv import Bid, Issue


class OpponentBids:
    """
        The received bids and the value statistics of the opponent in AgentLG.
    """

    oppBids: List[Bid]                                  #: Received bids
    statistic: Dict[Issue, Dict[str, int]]              #: The number of observation for each value under each issue
    maxUtilityBidForMe: Optional[Bid]                   #: The received bid with the highest utility for me
    preference: nenv.Preference                         #: My preferences

    def __init__(self, preference: nenv.Preference):
        """
            Constructor

            :param preference: My preferences
        """
        self.oppBids = []
        self.statistic = {issue: {} for issue in preference.issues}
        self.maxUtilityBidForMe = None
        self.preference = preference

    def addBid(self, bid: Bid):
        """
            Add the received bid into the history and the value statistics.

            :param bid: Received bid
            :return: Nothing
        """
        self.oppBids.append(bid)

        for issue in self.statistic:
            self.statistic[issue][bid[issue]] = self.statistic[issue].get(bid[issue], 0) + 1

        if len(self.oppBids) == 1 or \
                self.preference.get_utility(self.maxUtilityBidForMe) < self.preference.get_utility(bid):
            self.maxUtilityBidForMe = bid

    def getOpponentBidUtility(self, bid: Bid) -> float:
        """
            The estimated opponent utility: the sum of the value counts divided by the count of the most offered value
            under each issue. The issues are not weighted.

            :param bid: Target bid
            :return: Estimated opponent utility
        """
        utility = 0.

        for issue, counts in self.statistic.items():
            if bid[issue] in counts:
                utility += counts[bid[issue]] / max(counts.values())

        return utility
