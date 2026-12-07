import math
from typing import List, Union, Optional, Tuple
import numpy as np
from numba import njit
from nenv.Preference import Preference
from nenv.Bid import Bid


TIE_DECIMALS: int = 10  #: Precision of the utility comparisons in the Pareto-Frontier and the domain metrics


@njit(cache=True)
def count_inversions(ranks: np.ndarray, size: int) -> int:
    """
        This method counts the pairs *i < j* with *ranks[i] > ranks[j]* via a Fenwick tree in :math:`O(n \\log n)`.

        :param ranks: Ranks in *[1, size]*
        :param size: Number of the distinct ranks
        :return: Number of the inversions
    """
    tree = np.zeros(size + 1, dtype=np.int64)
    inversions = 0

    for i in range(len(ranks) - 1, -1, -1):  # The smaller ranks on the right of each element
        k = ranks[i] - 1

        while k > 0:
            inversions += tree[k]
            k -= k & -k

        k = ranks[i]

        while k <= size:
            tree[k] += 1
            k += k & -k

    return inversions


class BidPoint:
    """
        BidPoint class holds the Bid object with the utilit values of each agent.
    """
    __bid: Optional[Bid]     #: Corresponding Bid object
    __utility_a: float       #: Utility value of AgentA
    __utility_b: float       #: Utility value of AgentB

    def __init__(self, bid: Optional[Bid], utility_a: float, utility_b: float):
        """
            Constructor

            :param bid: Corresponding Bid object
            :param utility_a: Utility value of AgentA
            :param utility_b: Utility value of AgentB
        """
        self.__bid = bid
        self.__utility_a = utility_a
        self.__utility_b = utility_b

    @property
    def bid(self) -> Optional[int]:
        """

            :return: Copy of Bid object without utility value
        """
        if self.__bid is None:
            return None

        return self.__bid.copy()

    @property
    def utility_a(self) -> float:
        """

            :return: Utility value of AgentA
        """
        return self.__utility_a

    @property
    def utility_b(self) -> float:
        """

            :return: Utility value of AgentB
        """
        return self.__utility_b

    @property
    def product_score(self) -> float:
        """

            :return: Product Score of this BidPoint
        """
        return self.__utility_a * self.__utility_b

    @property
    def social_welfare(self) -> float:
        """

            :return: Social welfate of this BidPoint
        """
        return self.__utility_a + self.__utility_b

    def distance(self, bid_point) -> float:
        """
            This method calculates the Euclidean distance between the BidPoints

            :Example:
                Example usage of distance calculation

                >>> bid_point1 = BidPoint(None, 1.0, 0.5)
                >>> bid_point2 = BidPoint(None, 0.5, 1.0)
                >>> distance = bid_point1.distance(bid_point2)
                >>> print(round(distance, 2)) # 0.71

            :param bid_point: Other BidPoint
            :return: Euclidean distance between bid points in the corresponding bid space
        """
        return math.sqrt((self.__utility_a - bid_point.utility_a) ** 2 + (self.__utility_b - bid_point.utility_b) ** 2)

    def dominate(self, bid_point) -> bool:
        """
            This method determine whether the bid point dominates the other one

            :param bid_point: Other BidPoint
            :return: Whether bid point dominates the other one
        """
        return ((self.utility_a > bid_point.utility_a or self.utility_b > bid_point.utility_b) and
                (self.utility_a >= bid_point.utility_a and self.utility_b >= bid_point.utility_b))

    def __sub__(self, bid_point) -> float:
        """
            *"-"* operator implementation that returns the distance between the bid points.

            :Example:
                Example usage of distance calculation

                >>> bid_point1 = BidPoint(None, 1.0, 0.5)
                >>> bid_point2 = BidPoint(None, 0.5, 1.0)
                >>> distance = bid_point1 - bid_point2
                >>> print(round(distance, 2)) # 0.71

            :param bid_point: Other BidPoint
            :return: Euclidean distance between bid points in the corresponding bid space
        """
        return self.distance(bid_point)

    def __eq__(self, other):
        """
            "==" operator implementation that compares the offer contents.

            :param other: Bid, BidPoint or offer content
            :return: Whether the offer contents are same, or not
        """
        if isinstance(other, BidPoint):
            return self.__bid.__eq__(other.__bid)
        else:
            return self.__bid.__eq__(other)

    def __str__(self):
        """

            :return: String version of the offer content
        """
        return self.__bid.__str__()

    def __hash__(self):
        """

            :return: The hash value of the offer content
        """
        return self.__bid.__hash__()

    def __repr__(self):
        """

            :return: The representation of the offer content
        """
        return self.__bid.__repr__()

    def __gt__(self, other):
        """
            ">" operator implementation to compare two BidPoints in terms of the nash product

            :param other: Another BidPoint that will be compared
            :return: bid_point > other
        """
        return self.product_score > other.product_score

    def __ge__(self, other):
        """
            ">=" operator implementation to compare two BidPoints in terms of the nash product

            :param other: Another BidPoint that will be compared
            :return: bid_point >= other
        """
        return self.product_score >= other.product_score

    def __lt__(self, other):
        """
            "<" operator implementation to compare two BidPoints in terms of the nash product

            :param other: Another BidPoint that will be compared
            :return: bid_point < other
        """
        return self.product_score < other.product_score

    def __le__(self, other):
        """
            "<=" operator implementation to compare two BidPoints in terms of the nash product

            :param other: Another BidPoint that will be compared
            :return: bid_point <= other
        """
        return self.product_score <= other.product_score


class BidSpace:
    """
        Bid space of preferences of the agents.
    """
    prefA: Preference                   #: Preferences of agentA
    prefB: Preference                   #: Preferences of agentB
    __bids: List[BidPoint]              #: The bid points of the bid space
    __nash_point: Optional[BidPoint]    #: Nash Point of the bid space
    __kalai_point: Optional[BidPoint]   #: Kalai Point of the bid space
    __pareto: Optional[List[BidPoint]]  #: Pareto-frontier of the bid space

    def __init__(self, prefA: Preference, prefB: Preference):
        """
            Constructor

            :param prefA: Preferences of agentA
            :param prefB: Preferences of agentB
        """
        self.prefA = prefA
        self.prefB = prefB
        self.__bids = []
        self.__nash_point = None
        self.__kalai_point = None
        self.__pareto = None

    @property
    def vectorized_utilities(self) -> Tuple[np.ndarray, np.ndarray]:
        """
            Utility values of all bids (in the order of *prefA.bids*) for both agents via matrix multiplication.

            :return: Utilities of AgentA, Utilities of AgentB
        """
        bids = self.prefA.vectorized_bids

        return bids @ self.prefA.weight_vector, bids @ self.prefB.weight_vector

    @property
    def bid_points(self):
        """
            The bid points of the bid space. It is initiated when the first call.

            :return: The bid points of the bid space
        """
        if len(self.__bids) > 0:
            return self.__bids

        utilities_a, utilities_b = self.vectorized_utilities

        self.__bids = [BidPoint(bid.copy_without_utility(), float(utilities_a[i]), float(utilities_b[i]))
                       for i, bid in enumerate(self.prefA.bids)]

        return self.__bids

    @property
    def pareto(self) -> List[BidPoint]:
        """
            The list of BidPoint on the Pareto-Frontier. A bid point is on the Pareto-Frontier if there is no other bid
            point which is at least as good for both agents and better for at least one agent. The list is sorted by
            the utilities of AgentA and AgentB in ascending order.

            :return: List of BidPoint on the Pareto-Frontier
        """
        if self.__pareto is not None:
            return self.__pareto

        utilities_a, utilities_b = self.vectorized_utilities

        # Sort by the utility of AgentA, then AgentB in descending order
        order = np.lexsort((-utilities_b, -utilities_a))
        sorted_a, sorted_b = utilities_a[order], utilities_b[order]

        # Utilities that differ only by a floating-point error (e.g., 0.1 + 0.2 and 0.3) are equal. Otherwise, a
        # dominated bid point can stay on the Pareto-Frontier and shift the Kalai point.
        tolerance = 10. ** -TIE_DECIMALS

        # Bid points with the same utility of AgentA are in the same group
        is_first = np.append(True, ~np.isclose(sorted_a[1:], sorted_a[:-1], rtol=0., atol=tolerance))
        group = np.cumsum(is_first) - 1

        group_best_b = np.maximum.reduceat(sorted_b, np.flatnonzero(is_first))  # The highest utility of AgentB
        best_b = np.append(-math.inf, np.maximum.accumulate(group_best_b)[:-1])  # Among the previous groups

        is_pareto = (np.isclose(sorted_b, group_best_b[group], rtol=0., atol=tolerance) &
                     (sorted_b > best_b[group]) & ~np.isclose(sorted_b, best_b[group], rtol=0., atol=tolerance))

        # Ascending order of (AgentA, AgentB) utilities, so that the frontier can be drawn as a line. Ties keep the
        # bid order since lexsort is stable.
        indices = np.sort(order[is_pareto])
        indices = indices[np.lexsort((utilities_b[indices], utilities_a[indices]))]

        self.__pareto = [BidPoint(self.prefA.bids[i].copy_without_utility(), float(utilities_a[i]),
                                  float(utilities_b[i])) for i in indices]

        return self.__pareto

    @property
    def nash_point(self) -> BidPoint:
        """
            The Bid Point which has the highest Nash Product. If there are multiple such bid points, the closest one to
            :math:`(1, 1)` is chosen, then the one with the higher utility of AgentA.

            :return: Nash point of the bid space as BidPoint
        """
        if self.__nash_point is not None:
            return self.__nash_point

        utilities_a, utilities_b = self.vectorized_utilities

        # The highest score, then the closest to (1, 1), then the higher utility of AgentA, then the first bid point
        scores = utilities_a * utilities_b
        candidates = np.flatnonzero(scores == scores.max())
        distances = np.sqrt((1. - utilities_a[candidates]) ** 2 + (1. - utilities_b[candidates]) ** 2)
        i = int(candidates[np.lexsort((candidates, -utilities_a[candidates], distances))[0]])

        self.__nash_point = BidPoint(self.prefA.bids[i].copy_without_utility(), float(utilities_a[i]),
                                     float(utilities_b[i]))

        return self.__nash_point

    @property
    def kalai_point(self) -> BidPoint:
        """
            The Bid Point on the Pareto-Frontier which has the lowest asymmetry (i.e., :math:`|u_A - u_B|`), as in
            Genius. If there are multiple such bid points, the closest one to :math:`(1, 1)` is chosen, then the one with
            the higher utility of AgentA.

            :return: Kalai point of the bid space as BidPoint
        """
        if self.__kalai_point is None:
            ideal_point = BidPoint(None, 1., 1.)

            # The lowest asymmetry, then the closest to (1, 1), then the higher utility of AgentA, then the first one
            self.__kalai_point = min(self.pareto, key=lambda bid_point: (abs(bid_point.utility_a - bid_point.utility_b),
                                                                         bid_point - ideal_point,
                                                                         -bid_point.utility_a))

        return self.__kalai_point

    @property
    def nash_score(self) -> float:
        """
            The highest Product Score

            :return: Product Score of the Nash point
        """
        return self.nash_point.product_score

    @property
    def kalai_social_welfare(self) -> float:
        """
            Social Welfare of the Kalai point

            :return: Social Welfare of the Kalai point
        """
        return self.kalai_point.social_welfare

    def calculate_opposition(self) -> float:
        """
            This method calculates the **opposition** score of this bid space.

            :return: Opposition score
        """
        return self.kalai_distance(BidPoint(None, 1., 1.))

    def calculate_balance_score(self) -> float:
        """
            This method calculates the **balance score** of this bid space.

            :return: Balance Score
        """
        utilities_a, utilities_b = self.vectorized_utilities

        # Difference between the i-th highest utilities of the agents
        return float(np.mean(np.sort(utilities_a) - np.sort(utilities_b)))

    def calculate_conflict_level(self) -> float:
        """
            This method calculates the **conflict level** of this bid space as in NegMAS [Mohammad2020]_: the ratio of
            the bid pairs whose utilities change in the opposite directions for the agents, among the pairs that are
            not equal for both agents. It is 1 for a zero-sum domain and 0 for the same preferences. NegMAS tests at
            most 10000 pairs in a random order; here, all pairs are counted exactly (i.e., the discordant pairs of
            Kendall's tau in :math:`O(n \\log n)`), so it is deterministic.

            .. [Mohammad2020] Yasser Mohammad, Shinji Nakadai, and Amy Greenwald. 2021. NegMAS: A Platform for
               Automated Negotiations. In PRIMA 2020: Principles and Practice of Multi-Agent Systems. Springer, Cham,
               343-351. <https://doi.org/10.1007/978-3-030-69322-0_23>

            :return: Conflict level in [0, 1]; 1 if no pair can be compared, as in NegMAS
        """
        utilities_a, utilities_b = self.vectorized_utilities
        a, b = np.round(utilities_a, TIE_DECIMALS), np.round(utilities_b, TIE_DECIMALS)
        n = len(a)

        # The pairs equal for both agents are skipped
        _, counts = np.unique(np.stack([a, b], axis=1), axis=0, return_counts=True)
        pairs = n * (n - 1) // 2 - int(np.sum(counts * (counts - 1) // 2))

        if pairs == 0:
            return 1.

        # Sorted by the utility of AgentA (ties: AgentB), a discordant pair is an inversion of AgentB's utilities
        values, ranks = np.unique(b[np.lexsort((b, a))], return_inverse=True)

        return count_inversions(ranks.astype(np.int64) + 1, len(values)) / pairs

    def calculate_balance_values(self) -> Tuple[float, float]:
        """
            This method calculates the **balance values** of this bid space as in the MiCRO analysis [deJonge2022]_.
            :math:`x_i` and :math:`y_i` are the *i*-th highest utilities of the agents, and *b* is the smallest *i*
            for which the bids with :math:`u_A \\geq x_i` and :math:`u_B \\geq y_i` intersect (i.e., the balance
            set). The balance values are the minimum utilities of the agents in the balance set; MiCRO never agrees
            below its balance value against a consistent opponent.

            .. [deJonge2022] Dave de Jonge. 2022. An Analysis of the Linear Bilateral ANAC Domains Using the MiCRO
               Benchmark Strategy. In Proceedings of the Thirty-First International Joint Conference on Artificial
               Intelligence (IJCAI-22), 223-229. <https://doi.org/10.24963/ijcai.2022/32>

            :return: Balance value of AgentA, Balance value of AgentB
        """
        utilities_a, utilities_b = self.vectorized_utilities
        a, b = np.round(utilities_a, TIE_DECIMALS), np.round(utilities_b, TIE_DECIMALS)
        sorted_a, sorted_b = np.sort(a), np.sort(b)
        n = len(a)

        # A bid is acceptable for an agent from the round 1 + (the number of the bids better for it)
        rounds = np.maximum(n - np.searchsorted(sorted_a, a, side="right"),
                            n - np.searchsorted(sorted_b, b, side="right")) + 1
        b_round = int(np.min(rounds))

        balance_set = (a >= sorted_a[n - b_round]) & (b >= sorted_b[n - b_round])

        return float(np.min(utilities_a[balance_set])), float(np.min(utilities_b[balance_set]))

    def calculate_balance_similarity(self) -> float:
        """
            This method calculates the **similarity score** of the MiCRO analysis (de Jonge, 2022; see
            *calculate_balance_values*), i.e., how close the balance values are to the Nash point:
            :math:`s = \\max(|x_N - x_\\beta|, |y_N - y_\\beta|)`. The lower it is, the closer MiCRO's thresholds are to
            the Nash bargaining solution (i.e., the easier the domain is for MiCRO).

            :return: Similarity score
        """
        balance_a, balance_b = self.calculate_balance_values()
        nash_point = self.nash_point

        return float(max(abs(nash_point.utility_a - balance_a), abs(nash_point.utility_b - balance_b)))

    def get_bid_point(self, bid: Bid) -> BidPoint:
        """
            This method converts given bid into *BidPoint* object

            :Example:
                Example of converting a Bid object to BidPoint object

                >>> bid_point = bid_space.get_bid_point(bid)

            :param bid: Corresponding bid that will be converted into BidPoint object
            :return:  that is converted from the given bid.
        """
        return BidPoint(bid, self.prefA.get_utility(bid), self.prefB.get_utility(bid))

    def nash_distance(self, target: Union[Bid, BidPoint]) -> float:
        """
            Euclidean distance between the target and Nash point

            :param target: The target as Bid or BidSpace
            :return: Euclidean distance
        """
        if isinstance(target, BidPoint):
            return target - self.nash_point
        if isinstance(target, Bid):
            return self.get_bid_point(target) - self.nash_point

    def kalai_distance(self, target: Union[Bid, BidPoint]) -> float:
        """
            Euclidean distance between the target and Kalai point

            :param target: The target as Bid or BidSpace
            :return: Euclidean distance
        """
        if isinstance(target, BidPoint):
            return target - self.kalai_point
        if isinstance(target, Bid):
            return self.get_bid_point(target) - self.kalai_point

    def get_common_bid(self, utility_a: Optional[float], utility_b: Optional[float]) -> BidPoint:
        """
            This method finds the common bid whose utilities are the closest to the given target utilities of both
            agents (i.e., the lowest Euclidean distance to the point :math:`(u_A, u_B)` in the bid space). If the target
            utility of an agent is *None*, only the target utility of the other agent is considered.

            :Example:
                Example of finding the common bid for the target utilities

                >>> bid_point = bid_space.get_common_bid(0.8, 0.6)
                >>> bid = bid_point.bid

            :param utility_a: Target utility value of AgentA, or None
            :param utility_b: Target utility value of AgentB, or None
            :return: The closest BidPoint to the target utilities
        """
        if utility_a is None and utility_b is None:
            raise ValueError("At least one target utility must be given.")

        utilities_a, utilities_b = self.vectorized_utilities

        distances = np.zeros(len(utilities_a))

        if utility_a is not None:
            distances += (utilities_a - utility_a) ** 2

        if utility_b is not None:
            distances += (utilities_b - utility_b) ** 2

        # The first bid point with the lowest distance
        i = int(np.argmin(distances))

        return BidPoint(self.prefA.bids[i].copy_without_utility(), float(utilities_a[i]), float(utilities_b[i]))

    def __len__(self):
        """
            The number of Bids

            :Example:
                You can get the number of bids:

                >>> size = len(bid_space)

            :return: Number of bids in the bid space
        """
        return len(self.bid_points)

    def __iter__(self):
        """
            This method helps you to iterate over all BidPoint in that BidSpace object. Example:

            :Example:
                Example for loop

                >>> for bid_point in bid_space:
                >>>     ...

            :return: List Iterator
        """
        return self.bid_points.__iter__()
