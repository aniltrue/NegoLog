from typing import List, Optional
from agents.Caduceus2015.SaneUtilitySpace import SaneUtilitySpace
import nenv
from nenv.BidSpace import BidSpace


class NashProductCalculator:
    utilitySpaces: List[SaneUtilitySpace]

    nashProduct: float
    nashBid: Optional[nenv.Bid]

    def __init__(self, utilitySpaces: list):
        self.utilitySpaces = utilitySpaces
        self.nashProduct = 0.
        self.nashBid = None

        for utilitySpace in utilitySpaces:
            utilitySpace.normalize()

    def calculate(self, pref: nenv.Preference):
        # Nash point via vectorized BidSpace (bilateral: own and the opponent's utility spaces)
        nash_point = BidSpace(self.utilitySpaces[0], self.utilitySpaces[1]).nash_point

        self.nashProduct = nash_point.utility_a * nash_point.utility_b

        if self.nashProduct > 0.:
            self.nashBid = nash_point.bid
