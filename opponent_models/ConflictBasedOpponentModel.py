import math
from functools import cmp_to_key
from typing import List, Dict, Tuple
from nenv.OpponentModel import AbstractOpponentModel
from nenv.Preference import Preference
from nenv.Bid import Bid
from nenv.Issue import Issue


class ConflictBasedOpponentModel(AbstractOpponentModel):
    """
        **Conflict-based opponent model**:
            It estimates the preference orderings of the opponent instead of directly estimating the evaluation values.
            It assumes that the opponent concedes over time. Therefore, an earlier offer is preferred over a later offer.
            When an offer is received, it is compared with all previous offers of the opponent, and the differences are
            stored in the comparison map. Single-issue differences give the ordering of the issue values, while
            multi-issue differences give the ordering of the issues. Then, the orderings are updated by the majority of
            the extracted comparisons. Finally, the value and issue weights are calculated from these orderings.
            [Keskin2023]_

        .. [Keskin2023] Mehmet Onur Keskin, Berk Buzcu, and Reyhan Aydoğan. Conflict-based negotiation strategy for human-agent negotiation. Applied Intelligence, 53(24):29741–29757, dec 2023. <https://doi.org/10.1007/s10489-023-05001-9>
    """

    offer_history: List[Bid]                                #: All offers received from the opponent
    comparison_map: List[List[Tuple[Issue, str, str]]]      #: Differences (issue, earlier value, later value) of each offer pair
    value_ordering: Dict[Issue, List[str]]                  #: Estimated value ordering for each issue (the least preferred first)
    issue_ordering: List[Issue]                             #: Estimated issue ordering (the least important first)

    def __init__(self, reference: Preference):
        super().__init__(reference)

        self.offer_history = []
        self.comparison_map = []

        # Initial belief is an arbitrary ordering, i.e., the order in the domain
        self.value_ordering = {issue: list(issue.values) for issue in reference.issues}
        self.issue_ordering = list(reference.issues)

        self.estimate_utility_space()

    @property
    def name(self) -> str:
        return "Conflict-Based Opponent Model"

    def update(self, bid: Bid, t: float):
        # Compare the current offer with all previous offers
        for offer in self.offer_history:
            differences = [(issue, offer[issue], bid[issue]) for issue in self.issue_ordering if offer[issue] != bid[issue]]

            if len(differences) > 0:
                self.comparison_map.append(differences)

        self.offer_history.append(bid.copy())

        # Extract the comparisons based on the current belief
        value_counts = {issue: {} for issue in self.issue_ordering}
        issue_counts = {}

        for differences in self.comparison_map:
            if len(differences) == 1:   # Earlier value is preferred over the later value
                issue, earlier_value, later_value = differences[0]

                value_counts[issue][earlier_value, later_value] = value_counts[issue].get((earlier_value, later_value), 0) + 1
            else:                       # Issues of the losses are more important than the issues of the gains
                losses = []
                gains = []

                for issue, earlier_value, later_value in differences:
                    if self.is_preferred(issue, earlier_value, later_value):
                        losses.append(issue)
                    else:
                        gains.append(issue)

                for loss_issue in losses:
                    for gain_issue in gains:
                        issue_counts[loss_issue, gain_issue] = issue_counts.get((loss_issue, gain_issue), 0) + 1

        # Update the value orderings by the majority
        for issue in self.issue_ordering:
            self.value_ordering[issue] = self.sort_by_majority(self.value_ordering[issue], value_counts[issue])

        # Update the issue ordering by the majority
        self.issue_ordering = self.sort_by_majority(self.issue_ordering, issue_counts)

        self.estimate_utility_space()

    def is_preferred(self, issue: Issue, value_a: str, value_b: str) -> bool:
        """
            This method checks whether the value A is preferred over the value B based on the current belief.

            :param issue: Corresponding issue
            :param value_a: Value A
            :param value_b: Value B
            :return: Whether the value A is preferred over the value B, or not
        """
        return self.value_ordering[issue].index(value_a) > self.value_ordering[issue].index(value_b)

    @staticmethod
    def sort_by_majority(ordering: list, counts: Dict[tuple, int]) -> list:
        """
            This method sorts the given items (the least preferred first) by the majority of the comparisons. In case of
            a tie, the current ordering is kept.

            :param ordering: Current ordering of the items (the least preferred first)
            :param counts: The number of observation for each (preferred, less preferred) pair
            :return: Updated ordering
        """
        def compare(a, b) -> int:
            a_over_b = counts.get((a, b), 0)
            b_over_a = counts.get((b, a), 0)

            if a_over_b > b_over_a:
                return 1

            if b_over_a > a_over_b:
                return -1

            return 1 if ordering.index(a) > ordering.index(b) else -1

        return sorted(ordering, key=cmp_to_key(compare))

    def estimate_utility_space(self):
        """
            This method calculates the value weights (Equation 2) and the issue weights (Equation 3) from the estimated
            orderings.

            :return: Nothing
        """
        for issue, values in self.value_ordering.items():
            for j, value in enumerate(values):
                self._pref[issue, value] = (j + 1.) / len(values)

        n = len(self.issue_ordering)
        middle = math.ceil(n / 2.)

        weights = [0.] * n
        weights[middle - 1] = 1. / n

        for i in range(middle, n):
            weights[i] = weights[i - 1] + weights[i - 1] / n

        for i in range(middle - 2, -1, -1):
            weights[i] = weights[i + 1] - weights[i + 1] / n

        total = sum(weights)

        for i, issue in enumerate(self.issue_ordering):
            self._pref[issue] = weights[i] / total
