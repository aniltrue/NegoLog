import math
from typing import Dict, List
from nenv.OpponentModel import AbstractOpponentModel
from nenv.Preference import Preference
from nenv.Bid import Bid
from nenv.Issue import Issue


class BuyogOpponentModel(AbstractOpponentModel):
    """
        **Buyog opponent model**:
            The frequency-based opponent model of AgentBuyog (ANAC 2015). It extends the frequency model of HardHeaded
            with a learning rate decreasing over time: both the issue weights and the evaluation values are learned
            mostly at the beginning of the negotiation, and nothing is learned at the deadline. [Fujita2017]_

            The learning rates are as follows:

            - **Issue weight**: The *golden value* :math:`c_w (1 - t^{L + 1}) / n` is added to the weights of the issues whose values do not change between two consecutive offers, and then the weights are normalized.

            - **Evaluation value**: :math:`\\lfloor c_v (1 - t^{L + 1}) \\rfloor` is added to the non-normalized (integer) evaluation of each offered value, which starts from 1. The estimated evaluation values are these evaluations divided by their maximum under each issue.

            where :math:`n` is the number of issues, :math:`c_w = 0.3`, :math:`c_v = 100` and :math:`L = 1.3` (the
            original adds its discount factor, i.e., 1 in NegoLog, to :math:`L`). The first offer only initiates the
            comparison; the model is updated from the second offer on.

        As in the original, the issue weights are set one by one via the Genius utility space, which renormalizes the
        weights of all issues after each change (see *setWeight*). Without it, the issue weights differ about
        :math:`10^{-3}` from the original, which shifts the estimated Kalai point of AgentBuyog.

        .. [Fujita2017] Fujita, K., Aydoğan, R., Baarslag, T., Hindriks, K., Ito, T., Jonker, C. (2017). The Sixth Automated Negotiating Agents Competition (ANAC 2015). In: Fujita, K., et al. Modern Approaches to Agent-based Complex Automated Negotiation. Studies in Computational Intelligence, vol 674. Springer, Cham. https://doi.org/10.1007/978-3-319-51563-2_9
    """

    issueWeightsConstant: float = 0.3           #: Learning rate of the issue weights
    issueValuesConstant: float = 100.           #: Learning rate of the evaluation values
    learningTimeController: float = 1.3         #: Time effect on the learning rates
    RENORMALCORR: float = 0.05                  #: Correction term of the weight renormalization in Genius
    opponent_bids: List[Bid]                    #: The list of received bids
    evaluations: Dict[Issue, Dict[str, int]]    #: Non-normalized (integer) evaluation of each value under each issue

    def __init__(self, reference: Preference):
        super().__init__(reference)

        self.opponent_bids = []
        self.evaluations = {issue: {value: 1 for value in issue.values} for issue in self._pref.issues}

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

        # Both learning rates decrease over time
        time_factor = 1 - math.pow(t, self.learningTimeController + 1.)

        # Issue weights
        number_of_unchanged = len([issue for issue in issues if bid[issue] == previous_bid[issue]])

        goldenValue = self.issueWeightsConstant * time_factor / len(issues)

        totalSum = 1. + goldenValue * number_of_unchanged
        maximumWeight = 1. - len(issues) * goldenValue / totalSum

        for issue in issues:
            if bid[issue] == previous_bid[issue] and self._pref[issue] < maximumWeight:
                self.setWeight(issue, (self._pref[issue] + goldenValue) / totalSum)
            else:
                self.setWeight(issue, self._pref[issue] / totalSum)

        # Evaluation values: integer evaluations, as in the original
        for issue in issues:
            self.evaluations[issue][bid[issue]] += int(self.issueValuesConstant * time_factor)

            for value in issue.values:
                self._pref[issue, value] = self.evaluations[issue][value]

        self._pref.normalize()

    def setWeight(self, issue: Issue, weight: float):
        """
            Set the weight of the issue as the Genius utility space does (*AdditiveUtilitySpace.setWeight*): after the
            change, the weights of all issues are renormalized to sum to 1 (*normalizeChildren*), and the weight of the
            issue is set back if the sum is still not about 1.

            :param issue: The issue
            :param weight: The new weight of the issue
            :return: Nothing
        """
        issues = self._pref.issues
        oldWeight = self._pref[issue]
        self._pref[issue] = weight

        if len(issues) == 1:
            self._pref[issue] = 1.

            return

        weightSum = sum(self._pref[other] for other in issues)
        diff = weightSum - 1.
        correctedWeightSum = weightSum + self.RENORMALCORR * len(issues)  # RENORMALCORR enlarges the total weight

        for other in issues:
            currentWeight = self._pref[other]
            self._pref[other] = max(0., currentWeight - diff * (currentWeight + self.RENORMALCORR) / correctedWeightSum)

        if not .98 < sum(self._pref[other] for other in issues) < 1.02:
            self._pref[issue] = oldWeight
