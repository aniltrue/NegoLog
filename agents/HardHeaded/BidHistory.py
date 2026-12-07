from typing import Tuple, List
import nenv


class BidHistory:
    """
        This class holds the offered bids of the agent.
    """
    myBids: List[Tuple[float, nenv.Bid]]    # Agent history
    pref: nenv.Preference                   # Preferences

    def __init__(self, pref: nenv.Preference):
        """
            Constructor

            :param pref: Preferences of the agent
        """
        self.pref = pref
        self.myBids = []
