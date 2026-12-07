import glob
import os
import random
from typing import List, Dict, Optional, Tuple, Union
import numpy as np
from nenv.Issue import Issue
from nenv.Bid import Bid
import json


class Preference:
    r"""
        Preference class represents the preferences of an agent during a negotiation session. It reads the profile data
        via json file. Thus, you can get the Issue and Issue-Value weights, reservation bid & value, bid space in that
        domain, the utility value of a bid.

        **Note**: Preference object is mutual.

        **Bid**:
            The Preference class provides all possible bids in that domains. A bid consists of a value for each issue in
            the given domain. In other words, any value combination is presented as a *Bid* object.

            **Note**: The issues and the possible values under each issue are pre-defined in the JSON file.

        **Utility**:
            Each value under each issue has a pre-defined **utility** value in range **[0.0, 1.0]**. Besides, each issue
            has a pre-defined **weight** value, and the summation of the issue weights equal to **1.0**. Hence, the
            utility of a bid can be calculated based on additive utility function.

            *Additive Utility Function*:

                .. math::
                    U_{bid} = \sum_i W_i V_i ({bid})

                    {s.t.,}

                    \sum_i W_i = 1.0

                    0.0 \leq V_i \leq 1.0

        **Vectorization**:
            The bids and the weights can also be represented as vectors to calculate the utilities via matrix
            multiplication: *utilities = vectorized_bids @ weight_vector*. Each column corresponds to an Issue-Value pair.
            The columns are sorted by the issue and value names; therefore, the preferences in the same domain share the
            same columns.

        **Reservation Bid & Value**:
            At the end of a negotiation session, if the agents fail to reach an agreement, they receive the *reservation
            utility* (i.e., *reservation value*). A profile may define a **reservation bid** (*reservationBid* in the
            JSON file); then, the reservation value is the utility of that bid. Without a reservation bid (i.e., *None*),
            the reservation value is **0**.

            **Note**: The reservation bid can vary for each profile.

    """
    profile_json_path: str                          #: JSON file path of this preference
    _issues: List[Issue]
    _issue_weights: Dict[Issue, float]
    _value_weights: Dict[Issue, Dict[str, float]]
    _bids: List[Bid]
    _reservation_bid: Optional[Bid]
    _columns: Optional[List[Tuple[Issue, str]]]
    _vectorized_bids: Optional[np.ndarray]
    _weight_vector: Optional[np.ndarray]

    def __init__(self, profile_json_path: Optional[str], generate_bids: bool = True):
        """
            Constructor

            :param profile_json_path: Profile json file's path
            :param generate_bids: Automatically generate the bids. *Default Value*: *True*
        """
        self.profile_json_path = profile_json_path if profile_json_path is not None else ""
        self._issues = []
        self._issue_weights = {}
        self._value_weights = {}
        self._bids = []
        self._reservation_bid = None
        self._columns = None
        self._vectorized_bids = None
        self._weight_vector = None

        if profile_json_path is None:
            return

        with open(profile_json_path, "r") as f:
            profile_data = json.load(f)

        for issue_name in profile_data["issueWeights"].keys():
            issue = Issue(issue_name, list(profile_data["issues"][issue_name].keys()))

            self._issues.append(issue)
            self._issue_weights[issue] = profile_data["issueWeights"][issue_name]

            self._value_weights[issue] = {}

            for value_name, value_weight in profile_data["issues"][issue_name].items():
                self._value_weights[issue][value_name] = value_weight

        self._reservation_bid = self._to_reservation_bid(profile_data.get("reservationBid"))

        # Generate bids
        if generate_bids:
            _ = self.bids

    @property
    def bids(self) -> List[Bid]:
        """
            This method provides the list of all possible bids in a domain. It extracts the bids on the first call.
            Also, the bids in the list are assigned the utility value, and they are sorted in descending order.

            :return: Sorted (in descending order) list of all bids in that domain
        """
        if len(self._bids) > 0:
            return self._bids

        bids = [Bid({}, -1)]

        # Generate all bid combinations
        for issue in self._issues:
            new_bids = []

            for value_name in issue.values:
                for bid in bids:
                    _bid = bid.copy()

                    _bid[issue] = value_name

                    new_bids.append(_bid)

            bids = new_bids

        # Assign the utility of a bid
        for bid in bids:
            bid.utility = self.get_utility(bid)

        # Sort them descending order
        bids = sorted(bids, reverse=True)

        self._bids = bids

        return bids

    def get_utility(self, bid: Bid) -> float:
        """
            This method calculates the utility value of a given bid.

            :param bid: Target bid
            :return: Utility value of the bid
        """
        utility = 0.

        for issue_name, value_name in bid:
            utility += self._issue_weights[issue_name] * self._value_weights[issue_name][value_name]

        return utility

    @property
    def columns(self) -> List[Tuple[Issue, str]]:
        """
            Issue-Value pairs corresponding to the columns of the vectorized bids and weight vector. They are sorted by
            the issue and value names.

            :return: List of Issue-Value pairs
        """
        if self._columns is None:
            self._columns = [(issue, value) for issue in sorted(self._issues, key=lambda issue: issue.name)
                             for value in sorted(issue.values)]

        return self._columns

    def vectorize(self, bid: Bid) -> np.ndarray:
        """
            This method encodes the given bid as a one-hot vector.

            :param bid: Target bid
            :return: One-hot encoded vector of the bid
        """
        return np.array([1. if bid[issue] == value else 0. for issue, value in self.columns])

    @property
    def vectorized_bids(self) -> np.ndarray:
        """
            One-hot encoded matrix of all bids in the same order with *bids*. It is generated on the first call.

            :return: Matrix of the bids (one row for each bid)
        """
        if self._vectorized_bids is None:
            self._vectorized_bids = np.array([self.vectorize(bid) for bid in self.bids])

        return self._vectorized_bids

    @property
    def weight_vector(self) -> np.ndarray:
        """
            Weight vector, i.e., the issue weight multiplied by the value weight for each column. It is generated on
            the first call.

            :return: Weight vector
        """
        if self._weight_vector is None:
            self._weight_vector = self.generate_weight_vector()

        return self._weight_vector

    def generate_weight_vector(self) -> np.ndarray:
        """
            This method generates the weight vector from the current Issue and Value weights.

            :return: Weight vector
        """
        return np.array([self._issue_weights[issue] * self._value_weights[issue][value] for issue, value in self.columns])

    def get_bid_at(self, target_utility: float) -> Bid:
        """
            This method returns the closest bid to provided target utility.

            :param target_utility: Target utility
            :return: The closest bid
        """
        return self.bids[self.__binary_search(target_utility)]

    def get_bids_at_range(self, lower_bound: float = 0., upper_bound: float = 1.) -> List[Bid]:
        r"""
            This method provides a list of bids in the utility range.

            .. math:: U_{bid} \in [U_{lower}, U_{upper}]

            :param lower_bound: The lower bound of the range
            :param upper_bound: The upper bound of the range
            :return: List of bids in that range.
        """
        lower_index = self.__binary_search(lower_bound)
        upper_index = self.__binary_search(upper_bound)

        bids = self.bids

        while upper_index >= 1 and bids[upper_index].utility == bids[upper_index - 1].utility:
            upper_index -= 1

        while lower_index < len(bids) - 2 and bids[lower_index].utility == bids[lower_index + 1].utility:
            lower_index += 1

        return bids[upper_index:lower_index + 1]

    def get_bids_at(self, target_utility: float, lower_bound: float = 0., upper_bound: float = 0.) -> List[Bid]:
        r"""
            This method provides a list of bids in the utility window.

            .. math:: U_{bid} \in [U_{lower}, U_{upper}]

            :param target_utility: Center of the utility window
            :param lower_bound: The lower bound of the *window = target_utility - lower_bound*
            :param upper_bound: The upper bound of the *window = target_utility + upper_bound*
            :return: List of bids in that window.
        """
        return self.get_bids_at_range(target_utility - lower_bound, target_utility + upper_bound)

    def get_random_bid(self, lower_bound: float = 0., upper_bound: float = 1.):
        """
            This method randomly selects a bid in a range [max(lower_bound, reservation_value), upper_bound]

            :param lower_bound: Minimum utility value that the bid can obtain. If *lower_bound < reservation_value*, **reservation value** will be used for the lower bound of the range. *Default = 0.0*
            :param upper_bound: Maximum utility value that the bid can obtain. *Default = 1.0*
            :return: Randomly selected bid in that utility range.
        """
        lower_bound = max(lower_bound, self.reservation_value)
        upper_bound = min(1., upper_bound)

        if lower_bound > upper_bound:
            return self.get_random_bid(upper_bound, lower_bound)

        target_utility = random.random() * (upper_bound - lower_bound) + lower_bound

        return self.get_bid_at(target_utility)

    def __binary_search(self, target_utility: float) -> int:
        """
            This method employs Binary-Search algorithm to find the index of the closest bid to the given target utility.

            :param target_utility: Target utility
            :return: Index of the closest bid to the target utility
        """
        bids = self.bids

        if target_utility >= bids[0].utility:
            return 0

        if target_utility <= bids[-1].utility:
            return len(bids) - 1

        low: int = 0
        high: int = len(bids) - 1

        while low <= high:
            mid: int = (high + low) // 2

            if target_utility < bids[mid].utility:
                low = mid + 1
            elif target_utility > bids[mid].utility:
                high = mid - 1
            else:
                return mid

        if abs(bids[low].utility - target_utility) < abs(bids[high].utility - target_utility):
            return low

        return high

    def __copy__(self):
        """
            A copy of this object

            :return: Copy of Preference object
        """
        return Preference(self.profile_json_path)

    def copy(self):
        """
            A copy of this object

            :return: Copy of Preference object
        """
        return self.__copy__()

    @property
    def issues(self) -> List[Issue]:
        """
            A copy of list of Issue in that domain

            :return: Copy of list of Issue in that domain
        """
        return self._issues.copy()

    def _to_reservation_bid(self, bid: Union[None, Bid, Dict[str, str]]) -> Optional[Bid]:
        """
            This method validates the given reservation bid, and converts it into a Bid object with its utility.

            :param bid: Reservation bid as Bid or offer content (i.e., Issue-Value pairs), or None
            :return: Reservation bid, or None
        """
        if bid is None:
            return None

        content = dict(bid.content if isinstance(bid, Bid) else bid)
        issues = {issue.name: issue for issue in self._issues}

        if {str(issue) for issue in content.keys()} != issues.keys():
            raise ValueError("Reservation bid must have a value for each issue.")

        content = {issues[str(issue)]: value for issue, value in content.items()}

        if any(value not in issue.values for issue, value in content.items()):
            raise ValueError("Reservation bid must consist of the values of the issues.")

        bid = Bid(content)
        bid.utility = self.get_utility(bid)

        return bid

    @property
    def reservation_bid(self) -> Optional[Bid]:
        """
            The reservation bid

            :return: Copy of the reservation bid, or None if it is not defined
        """
        if self._reservation_bid is None:
            return None

        return self._reservation_bid.copy()

    @property
    def reservation_value(self) -> float:
        """
            The reservation value, i.e., the utility of the reservation bid

            :return: Utility of the reservation bid, or 0 if it is not defined
        """
        if self._reservation_bid is None:
            return 0.

        return self._reservation_bid.utility

    @property
    def issue_weights(self) -> Dict[Issue, float]:
        """
            Copy of dictionary of Issue-Weight pairs.

            :return: Copy of dictionary of Issue-Weight pairs.
        """
        return self._issue_weights.copy()

    @property
    def value_weights(self) -> Dict[Issue, Dict[str, float]]:
        """
            Copy of dictionary of Issue-Value - Weight pairs

            :return: Copy of dictionary of Issue-Value - Weight pairs
        """
        return self._value_weights.copy()

    @property
    def max_util_bid(self) -> Bid:
        """
            The maximum utility value in the bid space

            :return: The maximum utility value in the bid space
        """
        return self.bids[0].copy()

    @property
    def min_util_bid(self) -> Bid:
        """
            The minimum utility value in the bid space

            :return: The minimum utility value in the bid space
        """
        return self.bids[-1].copy()


def is_domain_folder(path: str) -> bool:
    """
        This method checks whether the folder is a domain folder, i.e., it has *profileA.json*, *profileB.json* and
        *specs.json*. The bid space image is optional.

        :param path: Path of the folder
        :return: Whether it is a domain folder
    """
    return all(os.path.isfile(os.path.join(path, file_name)) for file_name in ["profileA.json", "profileB.json",
                                                                                "specs.json"])


def domain_folder(domain_name: str) -> Union[None, str]:
    """
        This method finds the folder of the domain, i.e., *domains/domain<name>/* or
        *domains/<namespace>/domain<name>/*. The domain names are unique in all namespaces.

        :param domain_name: The name of the domain
        :return: Path of the domain folder, or *None* if it cannot be found
    """
    paths = [path for path in glob.glob(os.path.join("domains", "**", glob.escape("domain%s" % domain_name)),
                                        recursive=True) if is_domain_folder(path)]

    return min(paths, key=len) if len(paths) > 0 else None  # Without namespace first


def domain_loader(domain_name: str) -> (Preference, Preference):
    """
        This method generates the Preferences for both parties based on the given domain no.

        :param domain_name: The name of the domain
        :return: Preferences of profileA, Preferences of profileB
    """
    domain_path = domain_folder(domain_name)

    if domain_path is None:
        raise FileNotFoundError(f"Domain ({domain_name}) cannot be found in 'domains' directory.")

    pref1 = Preference(os.path.join(domain_path, "profileA.json"))
    pref2 = Preference(os.path.join(domain_path, "profileB.json"))

    return pref1, pref2
