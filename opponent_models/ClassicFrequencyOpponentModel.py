from typing import List, Dict
from nenv.OpponentModel import AbstractOpponentModel
from nenv.Preference import Preference
from nenv.Bid import Bid, Issue


class ClassicFrequencyOpponentModel(AbstractOpponentModel):
    """
        **Classical Frequency-based opponent model**:
            The frequency model of HardHeaded agent. It assumes that the opponent concedes less on important issues,
            and that the preferred values appear more often in the opponent's offers. [Krimpen2013]_

            In the classical frequency-based approaches, agents have two heuristics:

            - The opponent concedes less on important issues.

            - The preferred values appear more often in the opponent's offers (i.e., a negotiator tends to offer the most desired values).

            Initially, all issues have the same weight. For each successive
            pair of offers, a *golden value* is added to the weights of the issues whose values did not change, and then
            the weights are normalized. If a given value for an issue appears more frequently, the evaluation value of that
            value increases. The evaluation values are normalized by the most repeated value.

        .. [Krimpen2013] van Krimpen, T., Looije, D., Hajizadeh, S. (2013). HardHeaded. In: Ito, T., Zhang, M., Robu, V., Matsuo, T. (eds) Complex Automated Negotiations: Theories, Models, and Software Competitions. Studies in Computational Intelligence, vol 435. Springer, Berlin, Heidelberg. <https://doi.org/10.1007/978-3-642-30737-9_17>
    """

    learning_coef: float = 0.2                      #: Learning coefficient to calculate the golden value
    learning_value_addition: float = 1.             #: Value count effect
    value_counts: Dict[Issue, Dict[str, float]]     #: The number of observation for each value under each issue
    opponent_bids: List[Bid]                        #: The list of received bids

    def __init__(self, reference: Preference):
        super().__init__(reference)

        self.opponent_bids = []
        self.value_counts = {issue: {value: 1. for value in issue.values} for issue in reference.issues}

    @property
    def name(self) -> str:
        return "Classic Frequency Opponent Model"

    def update(self, bid: Bid, t: float):
        self.opponent_bids.append(bid)

        # There must be at least two received bids
        if len(self.opponent_bids) < 2:
            return

        previous_bid = self.opponent_bids[-2]
        issues = self._pref.issues

        number_of_unchanged = len([issue for issue in issues if bid[issue] == previous_bid[issue]])

        # The value to be added to the weights of unchanged issues before normalization
        golden_value = self.learning_coef / len(issues)
        total_sum = 1. + golden_value * number_of_unchanged
        maximum_weight = 1. - len(issues) * golden_value / total_sum

        for issue in issues:
            if bid[issue] == previous_bid[issue] and self._pref[issue] < maximum_weight:
                self._pref[issue] = (self._pref[issue] + golden_value) / total_sum
            else:
                self._pref[issue] = self._pref[issue] / total_sum

        for issue in issues:
            self.value_counts[issue][bid[issue]] += self.learning_value_addition

            for value in issue.values:
                self._pref[issue, value] = self.value_counts[issue][value]

        # Issue weights sum to 1, and the evaluation values are normalized by the most repeated value
        self._pref.normalize()
