from typing import Dict
from nenv.OpponentModel import AbstractOpponentModel
from nenv.Preference import Preference
from nenv.Bid import Bid, Issue


class GeniusWebFrequencyOpponentModel(AbstractOpponentModel):
    """
        **GeniusWeb Frequency opponent model**:
            The default frequency-based opponent model of GeniusWeb (*FrequencyOpponentModel*) [GeniusWeb]_. It is
            also the opponent model of LuckyAgent2022 [Ebrahimnezhad2022]_.

            - Each issue weight is ``1 / number_of_issues``.

            - Each evaluation value is ``frequency / number_of_received_bids``. Unlike the other frequency models, the evaluation values are not normalized by the most offered value.

        .. [GeniusWeb] GeniusWeb: An open architecture for negotiation via the internet. <https://tracinsy.ewi.tudelft.nl/pubtrac/GeniusWeb>
        .. [Ebrahimnezhad2022]  A. Ebrahimnezhad and F. Nassiri-Mofakham, LuckyAgent2022: A Stop-Learning Multi-Armed Bandit Automated Negotiating Agent. 2022 13th International Conference on Information and Knowledge Technology (IKT), Karaj, Iran, Islamic Republic of, 2022, pp. 1-6, doi: 10.1109/IKT57960.2022.10039035.
    """

    frequencies: Dict[Issue, Dict[str, int]]    #: Frequency of each value
    total_bids: int                             #: Number of received bids

    def __init__(self, reference: Preference):
        super().__init__(reference)

        self.frequencies = {issue: {value: 0 for value in issue.values} for issue in reference.issues}
        self.total_bids = 0

    @property
    def name(self) -> str:
        return "GeniusWeb Frequency Opponent Model"

    def update(self, bid: Bid, t: float):
        self.total_bids += 1

        for issue in self._pref.issues:
            self.frequencies[issue][bid[issue]] += 1

        # Value weights are the fractions of the received bids (not normalized by the maximum)
        for issue in self._pref.issues:
            for value in issue.values:
                self._pref[issue, value] = self.frequencies[issue][value] / self.total_bids
