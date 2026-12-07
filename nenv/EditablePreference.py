from typing import Dict, Optional, Union
import numpy as np
from .Preference import Preference, Issue, Bid


class EditablePreference(Preference):
    def __init__(self, issue_weights: Dict[str, float], issues: Dict[str, Dict[str, float]],
                 reservation_bid: Union[None, Bid, Dict[str, str]] = None, generate_bids: bool = True):
        """
            Constructor

            :param issue_weights: Issue weights as IssueName - Weight pairs
            :param issues: Value weights as IssueName - (ValueName - Weight) pairs
            :param reservation_bid: Reservation bid as Bid or offer content (i.e., IssueName - ValueName pairs). Without
                                    a reservation bid (i.e., *None*, by default), the reservation value is 0.
            :param generate_bids: Automatically generate the bids. *Default Value*: *True*
        """
        super().__init__(None)

        self.profile_json_path = ""
        self._issues = []
        self._issue_weights = {}
        self._value_weights = {}
        self._bids = []

        for issue_name in issue_weights.keys():
            issue = Issue(issue_name, list(issues[issue_name].keys()))

            self._issues.append(issue)
            self._issue_weights[issue] = issue_weights[issue_name]

            self._value_weights[issue] = {}

            for value_name, value_weight in issues[issue_name].items():
                self._value_weights[issue][value_name] = value_weight

        self._reservation_bid = self._to_reservation_bid(reservation_bid)

        # Normalize to ensure that weights and utilities are valid
        self.normalize()

        # Generate bids
        if generate_bids:
            _ = self.bids

    @property
    def weight_vector(self) -> np.ndarray:
        """
            Weight vector, i.e., the issue weight multiplied by the value weight for each column. Since the weights can
            be changed, it is generated on each call.

            :return: Weight vector
        """
        return self.generate_weight_vector()

    def __getitem__(self, key) -> float:
        """
            You can reach Issue and Value weight as shown in below:

            - **For Issue Weight**, you can use Issue object or IssueName (as string):
                *estimated_preference[Issue]* or *estimated_preference[IssueName]*

            - **For Value Weight**: you can use Issue-Value pair where Issue is an Issue object or IssueName as string:
                *estimated_preference[Issue, Value]* or *estimated_preference[IssueName, Value]*

            :param key: Issue or Issue-Value pair or IssueName-Value pair
            :return: Weight of Issue or Value
        """
        if isinstance(key, tuple) and len(key) == 2:
            return self._value_weights[key[0]][key[1]]

        return self._issue_weights[key]

    def __setitem__(self, key, weight: float):
        """
            You can reach Issue and Value weight as shown in below:

            - **For Issue Weight**, you can use Issue object or IssueName (as string):
                *estimated_preference[Issue] = 0.5* or *estimated_preference[IssueName] = 0.5*

            - **For Value Weight**: you can use Issue-Value pair where Issue is an Issue object or IssueName as string:
                *estimated_preference[Issue, Value] = 0.5* or *estimated_preference[IssueName, Value] = 0.5*

            :param key: Issue or Issue-Value pair or IssueName-Value pair
            :return: Weight of Issue or Value
            """
        if isinstance(key, tuple) and len(key) == 2:
            self._value_weights[key[0]][key[1]] = weight
        else:
            self._issue_weights[key] = weight

    def get_issue_weight(self, issue: Issue) -> float:
        """
            Get the weight of an issue

            :param issue: Issue object or IssueName as string
            :return: Weight of corresponding Issue
        """
        return self._issue_weights[issue]

    def get_value_weight(self, issue: Issue, value: str) -> float:
        """
            Get the utility (weight) of a value under an issue

            :param issue: Issue object or IssueName as string
            :param value: Value as string
            :return: Weight of corresponding Issue-Value pair
        """
        return self._value_weights[issue][value]

    def set_issue_weight(self, issue: Issue, weight: float):
        """
            Change Issue Weight

            :param issue: Issue object or IssueName as string
            :param weight: New weight that will be assigned
            :return: Nothing
        """
        self._issue_weights[issue] = weight

    def set_value_weight(self, issue: Issue, value: str, weight: float):
        """
            Change Value weight

            :param issue: Issue object or IssueName as string
            :param value: Value as string
            :param weight: New weight that will be assigned
            :return: Nothing
        """
        self._value_weights[issue][value] = weight

    def set_reservation_bid(self, bid: Union[None, Bid, Dict[str, str]]):
        """
            Change *reservation* bid. Without a reservation bid (i.e., *None*), the reservation value is 0.

            :param bid: New reservation bid as Bid or offer content (i.e., IssueName - ValueName pairs), or None
            :return: Nothing
        """
        self._reservation_bid = self._to_reservation_bid(bid)

    @property
    def reservation_bid(self) -> Optional[Bid]:
        """
            The reservation bid with its utility. Since the weights can be changed, its utility is calculated on each
            call.

            :return: Copy of the reservation bid, or None if it is not defined
        """
        if self._reservation_bid is None:
            return None

        return Bid(self._reservation_bid.content.copy(), self.get_utility(self._reservation_bid))

    @property
    def reservation_value(self) -> float:
        """
            The reservation value, i.e., the utility of the reservation bid. Since the weights can be changed, it is
            calculated on each call.

            :return: Utility of the reservation bid, or 0 if it is not defined
        """
        if self._reservation_bid is None:
            return 0.

        return self.get_utility(self._reservation_bid)

    def __copy__(self):
        """
            A copy of this object. The weights are copied as they are (i.e., without normalization); the domain
            information (i.e., the issues, the bids and the vectorized bids) is shared since it does not change.
            Therefore, the utilities of the bids are not updated.

            :return: Copy of EditablePreference object
        """
        preference = EditablePreference.__new__(EditablePreference)

        preference.profile_json_path = self.profile_json_path
        preference._reservation_bid = self._reservation_bid

        # Copy the weights
        preference._issue_weights = self._issue_weights.copy()
        preference._value_weights = {issue: values.copy() for issue, values in self._value_weights.items()}
        preference._weight_vector = None

        # Share the domain information
        preference._issues = self._issues
        preference._bids = self._bids
        preference._columns = self._columns
        preference._vectorized_bids = self._vectorized_bids

        return preference

    def normalize(self):
        """
            This method normalize the Issue and Value weights.

            * Value weights must be in **[0.0-1.0]** range

            * Sum of Issue weights must be **1.0**

            :return: Nothing
        """
        issue_total = sum(self._issue_weights.values())

        for issue in self.issues:
            if issue_total == 0:
                self._issue_weights[issue] = 1. / len(self.issues)
            else:
                self._issue_weights[issue] /= issue_total
