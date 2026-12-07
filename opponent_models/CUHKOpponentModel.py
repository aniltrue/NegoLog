from typing import List, Dict
from nenv.OpponentModel import AbstractOpponentModel
from nenv.EstimatedPreference import EstimatedPreference
from nenv.Preference import Preference
from nenv.Bid import Bid, Issue


class CUHKOpponentModel(AbstractOpponentModel):
    """
        **CUHK opponent model**:
            The frequency-based opponent model of CUHKAgent. It counts how many times each issue value appears in the
            opponent's offers. Repeated offers are also counted while the history contains at most 100 distinct bids.
            After that, the value counts are no longer updated. It does not learn the issue weights; therefore, the
            issue weights are equal. The value weights are the counts divided by the maximum count under that issue.
            [Hao2014]_

        .. [Hao2014] Hao, J., Leung, Hf. (2014). CUHKAgent: An Adaptive Negotiation Strategy for Bilateral Negotiations over Multiple Items. In: Marsa-Maestre, I., Lopez-Carmona, M., Ito, T., Zhang, M., Bai, Q., Fujita, K. (eds) Novel Insights in Agent-based Complex Automated Negotiation. Studies in Computational Intelligence, vol 535. Springer, Tokyo. <https://doi.org/10.1007/978-4-431-54758-7_11>
    """

    bid_history: List[Bid]                      #: The list of distinct bids received from the opponent
    value_counts: Dict[Issue, Dict[str, int]]   #: The number of observation for each value under each issue
    maximum_bids_stored: int                    #: Value counts are updated until this number of distinct bids

    def __init__(self, reference: Preference):
        super().__init__(reference)

        self.bid_history = []
        self.maximum_bids_stored = 100
        self.value_counts = {}

        for issue in reference.issues:
            self.value_counts[issue] = {value: 0 for value in issue.values}

    @property
    def name(self) -> str:
        return "CUHK Opponent Model"

    def update(self, bid: Bid, t: float):
        if bid not in self.bid_history:
            self.bid_history.append(bid.copy())

        if len(self.bid_history) <= self.maximum_bids_stored:
            for issue, value in bid:
                self.value_counts[issue][value] += 1

    @property
    def preference(self) -> EstimatedPreference:
        for issue in self._pref.issues:
            self._pref[issue] = 1.

            for value in issue.values:
                self._pref[issue, value] = self.value_counts[issue][value]

        self._pref.normalize()

        return self._pref
