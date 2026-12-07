from typing import Dict, List

from nenv import AbstractOpponentModel, Bid, Preference
from nenv.Issue import Issue


class TemplateFrequencyOpponentModel(AbstractOpponentModel):
    """
        **Template Frequency opponent model**:
            A minimal frequency-based opponent model: the value weights are the value counts in the opponent's offers
            divided by the maximum count under the issue, and an issue whose value does not change between two
            consecutive offers gains weight [Krimpen2013]_.

        .. [Krimpen2013] van Krimpen, T., Looije, D., Hajizadeh, S. (2013). HardHeaded. In: Complex Automated Negotiations: Theories, Models, and Software Competitions. Studies in Computational Intelligence, vol 435. Springer. <https://doi.org/10.1007/978-3-642-30737-9_17>
    """
    issue_gain: float = 0.1                         #: Weight added to an unchanged issue before normalization
    value_counts: Dict[Issue, Dict[str, float]]     #: Number of observations of each value
    received_bids: List[Bid]                        #: Received bids

    def __init__(self, reference: Preference):
        super().__init__(reference)  # self._pref: uniform EstimatedPreference of the domain

        self.value_counts = {issue: {value: 0. for value in issue.values} for issue in reference.issues}
        self.received_bids = []

    @property
    def name(self) -> str:
        return "Template Frequency Opponent Model"

    def update(self, bid: Bid, t: float):
        self.received_bids.append(bid)

        for issue in self._pref.issues:
            self.value_counts[issue][bid[issue]] += 1.

            if len(self.received_bids) > 1 and bid[issue] == self.received_bids[-2][issue]:
                self._pref[issue] = self._pref[issue] + self.issue_gain

            for value in issue.values:
                self._pref[issue, value] = self.value_counts[issue][value]

        self._pref.normalize()  # Issue weights sum to 1; values are divided by the maximum under each issue
