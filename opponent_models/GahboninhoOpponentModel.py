from typing import Dict, List
from nenv.OpponentModel import AbstractOpponentModel
from nenv.Preference import Preference
from nenv.Bid import Bid, Issue


class GahboninhoOpponentModel(AbstractOpponentModel):
    """
        **Gahboninho opponent model**:
            The opponent model of Gahboninho (ANAC 2011). It considers only the distinct offers of the opponent. The
            evaluation values depend on how often the values are offered, and the issues on which the opponent insists
            on the same values are assumed to be more important. [BenAdar2013]_

            The weights are calculated as follows:

            - **Evaluation value**: The importance of a value is the number of times it is offered. The first offered value of each issue gets a bonus of *(number of updates // number of values)*, since the opponent is assumed to start with its best values. The evaluation value is the importance divided by the maximum importance under that issue.

            - **Issue weight**: The distinct importance levels of an issue are ranked. The variance of the ranks (weighted by the value counts and normalized by the number of values) is calculated for each issue. An issue with a lower variance (i.e., the opponent insists on the same values) is assumed to be more important: the weight is inversely proportional to the variance, and an issue with zero variance gets the weight of the issue with the minimum non-zero variance multiplied by 3. Then, the issue weights are normalized to sum to 1.

            It follows the implementation in Genius.

        .. [BenAdar2013] Ben Adar, M., Sofy, N., Elimelech, A. (2013). Gahboninho: Strategy for Balancing Pressure and Compromise in Automated Negotiation. In: Ito, T., Zhang, M., Robu, V., Matsuo, T. (eds) Complex Automated Negotiations: Theories, Models, and Software Competitions. Studies in Computational Intelligence, vol 435. Springer, Berlin, Heidelberg. <https://doi.org/10.1007/978-3-642-30737-9_13>
    """

    opponent_bids: List[Bid]                        #: The distinct bids received from the opponent
    value_counts: Dict[Issue, Dict[str, int]]       #: The number of observation for each value under each issue
    first_values: Dict[Issue, str]                  #: The first offered value of each issue
    variances: Dict[Issue, float]                   #: The variance of the importance ranks of each issue

    def __init__(self, reference: Preference):
        super().__init__(reference)

        self.opponent_bids = []
        self.value_counts = {issue: {value: 0 for value in issue.values} for issue in reference.issues}
        self.first_values = {}
        self.variances = {issue: 0. for issue in reference.issues}

    @property
    def name(self) -> str:
        return "Gahboninho Opponent Model"

    def get_importance(self, issue: Issue, value: str) -> int:
        """
            The importance of a value: its count, with a bonus for the first offered value.

            :param issue: Target issue
            :param value: Target value
            :return: Importance of the value
        """
        if self.first_values.get(issue) == value:
            return self.value_counts[issue][value] + len(self.opponent_bids) // len(issue.values)

        return self.value_counts[issue][value]

    def update(self, bid: Bid, t: float):
        # Only the distinct bids are considered
        if bid in self.opponent_bids:
            return

        self.opponent_bids.append(bid.copy())

        for issue in self._pref.issues:
            value = bid[issue]

            if issue not in self.first_values:
                self.first_values[issue] = value

            self.value_counts[issue][value] += 1

            # Distinct importance levels (the latest value wins the ties as in the TreeMap of the original)
            values_by_importance = {}
            total_importance = 0
            most_importance = 0

            for issue_value in issue.values:
                importance = self.get_importance(issue, issue_value)
                values_by_importance[importance] = issue_value
                total_importance += importance
                most_importance = max(most_importance, importance)

            ranked_values = [values_by_importance[importance] for importance in sorted(values_by_importance)]

            # Weighted average rank and the variance of the ranks
            average_rank = sum(rank * self.get_importance(issue, issue_value)
                               for rank, issue_value in enumerate(ranked_values)) / total_importance

            self.variances[issue] = sum(self.value_counts[issue][issue_value] *
                                        ((average_rank - rank) / len(issue.values)) ** 2
                                        for rank, issue_value in enumerate(ranked_values)) / total_importance

            for issue_value in issue.values:
                self._pref[issue, issue_value] = self.get_importance(issue, issue_value) / most_importance

        # Issue weights are inversely proportional to the variances
        non_zero_variances = [variance for variance in self.variances.values() if variance != 0]

        if len(non_zero_variances) == 0:
            for issue in self._pref.issues:
                self._pref[issue] = 1. / len(self._pref.issues)

            return

        unit = min(non_zero_variances) / 3.

        weights = {issue: 1. if variance == 0 else unit / variance for issue, variance in self.variances.items()}
        total_weight = sum(weights.values())

        for issue in self._pref.issues:
            self._pref[issue] = weights[issue] / total_weight
