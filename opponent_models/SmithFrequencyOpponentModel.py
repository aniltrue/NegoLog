from typing import Dict
from nenv.OpponentModel import AbstractOpponentModel
from nenv.Preference import Preference
from nenv.Bid import Bid, Issue


class SmithFrequencyOpponentModel(AbstractOpponentModel):
    """
        **Smith Frequency opponent model**:
            The frequency-based opponent model of Agent Smith (ANAC 2010). It counts how many times each issue value
            appears in the opponent's offers; the issues on which the opponent repeats the same value are assumed to
            be more important. [vanGalenLast2012]_

            The weights are calculated as follows:

            - The evaluation value of an issue value is its count divided by the number of received offers.

            - The weight of an issue is the count of its most offered value divided by the number of received offers. Then, the issue weights are normalized to sum to 1. Therefore, the issues on which the opponent repeats the same value are assumed to be more important.

            Unlike the other frequency models, the evaluation values are not normalized by the most offered value. It
            follows the implementation in Genius (*SmithFrequencyModel*).

        .. [vanGalenLast2012] van Galen Last, N. (2012). Agent Smith: Opponent Model Estimation in Bilateral Multi-issue Negotiation. In: Ito, T., Zhang, M., Robu, V., Fatima, S., Matsuo, T. (eds) New Trends in Agent-Based Complex Automated Negotiations. Studies in Computational Intelligence, vol 383. Springer, Berlin, Heidelberg. <https://doi.org/10.1007/978-3-642-24696-8_12>
    """

    value_counts: Dict[Issue, Dict[str, int]]   #: The number of observation for each value under each issue
    number_of_bids: int                         #: The number of received bids

    def __init__(self, reference: Preference):
        super().__init__(reference)

        self.number_of_bids = 0
        self.value_counts = {issue: {value: 0 for value in issue.values} for issue in reference.issues}

    @property
    def name(self) -> str:
        return "Smith Frequency Opponent Model"

    def update(self, bid: Bid, t: float):
        self.number_of_bids += 1

        for issue, value in bid:
            self.value_counts[issue][value] += 1

        # The sum of the issue weights before the normalization
        total_weight = sum(max(counts.values()) for counts in self.value_counts.values()) / self.number_of_bids

        for issue in self._pref.issues:
            self._pref[issue] = max(self.value_counts[issue].values()) / self.number_of_bids / total_weight

            for value in issue.values:
                self._pref[issue, value] = self.value_counts[issue][value] / self.number_of_bids
