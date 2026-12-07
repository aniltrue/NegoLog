from typing import Dict
from nenv.OpponentModel import AbstractOpponentModel
from nenv.Preference import Preference
from nenv.Bid import Bid, Issue


class ANLFrequencyOpponentModel(AbstractOpponentModel):
    r"""
        **ANL Frequency opponent model**:
            The frequency-based opponent model of the template agent of the Automated Negotiation League (ANL) 2022
            in GeniusWeb [Renting2022]_. It is also the opponent model of the top ranked agents of ANL 2022 and 2023
            such as ChargingBoul, Agent007, ExploitAgent and AntHeartAgent [Aydogan2023]_. It counts how many times each
            issue value appears in the opponent's offers.

            - **Issue weight**: If the offered values of an issue spread over all values equally, the issue is likely not important for the opponent. If the opponent always offers the same value, the issue is likely important:

            .. math:: w_i = \frac{c_i^{max} - n / |V_i|}{n - n / |V_i|}

            where :math:`n` is the number of received offers, :math:`c_i^{max}` is the count of the most offered value
            and :math:`|V_i|` is the number of values of the issue. Then, the issue weights are normalized to sum to 1.

            - **Evaluation value**: The counts are transformed depending on the issue weight. The values which are never offered get 0:

            .. math:: e_i(v) = \frac{(c_i(v) + 1)^{1 - w_i} - 1}{(c_i^{max} + 1)^{1 - w_i} - 1}

        .. [Renting2022] Bram M. Renting. ANL 2022 template agent. <https://github.com/brenting/ANL-2022-example-agent>
        .. [Aydogan2023] Aydoğan, R., Baarslag, T., Fujita, K., Hoos, H.H., Jonker, C.M., Mohammad, Y., Renting, B.M. (2023). The 13th International Automated Negotiating Agent Competition Challenges and Results. In: Recent Advances in Agent-Based Negotiation: Applications and Competition Challenges. IJCAI 2022. Studies in Computational Intelligence, vol 1092. Springer, Singapore. <https://doi.org/10.1007/978-981-99-0561-4_5>
    """

    value_counts: Dict[Issue, Dict[str, int]]   #: The number of observation for each value under each issue
    number_of_bids: int                         #: The number of received bids

    def __init__(self, reference: Preference):
        super().__init__(reference)

        self.number_of_bids = 0
        self.value_counts = {issue: {value: 0 for value in issue.values} for issue in reference.issues}

    @property
    def name(self) -> str:
        return "ANL Frequency Opponent Model"

    def update(self, bid: Bid, t: float):
        self.number_of_bids += 1

        for issue, value in bid:
            self.value_counts[issue][value] += 1

        for issue in self._pref.issues:
            max_count = max(self.value_counts[issue].values())
            equal_shares = self.number_of_bids / len(issue.values)

            # An issue with a single value is always offered with the same value
            if self.number_of_bids == equal_shares:
                weight = 1.
            else:
                weight = (max_count - equal_shares) / (self.number_of_bids - equal_shares)

            self._pref[issue] = weight

            for value in issue.values:
                count = self.value_counts[issue][value]

                if count == 0:
                    self._pref[issue, value] = 0.
                elif weight < 1:
                    self._pref[issue, value] = ((count + 1) ** (1 - weight) - 1) / ((max_count + 1) ** (1 - weight) - 1)
                else:
                    self._pref[issue, value] = 1.

        # Issue weights sum to 1 (equal weights if all of them are 0). The evaluation values are already in [0, 1].
        self._pref.normalize()
