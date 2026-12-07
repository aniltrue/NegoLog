import math
from typing import List
from nenv.OpponentModel import AbstractOpponentModel
from nenv.Preference import Preference
from nenv.Bid import Bid


class BuyogOpponentModel(AbstractOpponentModel):
    """
        **Buyog opponent model**:
            The frequency-based opponent model of AgentBuyog (ANAC 2015). It extends the frequency model of HardHeaded
            with time-dependent learning rates: the issue weights are learned mostly at the beginning of the
            negotiation, while the evaluation values are learned mostly near the deadline. [Fujita2017]_

            The learning rates are as follows:

            - **Issue weight**: The *golden value* :math:`c_w (1 - t^{L + 1}) / n` is added to the weights of the issues whose values do not change between two consecutive offers, and then the weights are normalized. The issue weights are learned mostly at the beginning of the negotiation.

            - **Evaluation value**: :math:`c_v t^{L + 1}` is added to the evaluation of the offered value, and the evaluation values are normalized by the maximum under each issue. The offers near the deadline are assumed to be more informative.

            where :math:`c_w = 0.3`, :math:`c_v = 100` and :math:`L = 1.3`.

        .. [Fujita2017] Fujita, K., Aydoğan, R., Baarslag, T., Hindriks, K., Ito, T., Jonker, C. (2017). The Sixth Automated Negotiating Agents Competition (ANAC 2015). In: Fujita, K., et al. Modern Approaches to Agent-based Complex Automated Negotiation. Studies in Computational Intelligence, vol 674. Springer, Cham. https://doi.org/10.1007/978-3-319-51563-2_9
    """

    issueWeightsConstant: float = 0.3           #: Learning rate of the issue weights
    issueValuesConstant: float = 100.           #: Learning rate of the evaluation values
    learningTimeController: float = 1.3         #: Time effect on the learning rates
    opponent_bids: List[Bid]                    #: The list of received bids

    def __init__(self, reference: Preference):
        super().__init__(reference)

        self.opponent_bids = []

    @property
    def name(self) -> str:
        return "Buyog Opponent Model"

    def update(self, bid: Bid, t: float):
        self.opponent_bids.append(bid)

        # There must be at least two received bids
        if len(self.opponent_bids) < 2:
            return

        previous_bid = self.opponent_bids[-2]
        issues = self._pref.issues

        number_of_unchanged = len([issue for issue in issues if bid[issue] == previous_bid[issue]])

        goldenValue = self.issueWeightsConstant * (1 - math.pow(t, self.learningTimeController + 1.)) / len(issues)

        totalSum = 1. + goldenValue * number_of_unchanged
        maximumWeight = 1. - len(issues) * goldenValue / totalSum

        for issue in issues:
            if bid[issue] == previous_bid[issue] and self._pref.issue_weights[issue] < maximumWeight:
                self._pref[issue] = (self._pref[issue] + goldenValue) / totalSum
            else:
                self._pref[issue] = self._pref[issue] / totalSum

        for issue in issues:
            self._pref[issue, bid[issue]] = self._pref[issue, bid[issue]] + \
                                            self.issueValuesConstant * math.pow(t, self.learningTimeController + 1.)

        self._pref.normalize()
