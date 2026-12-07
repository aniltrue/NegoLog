import numpy as np
from opponent_models.AbstractCOMBOpponentModel import AbstractCOMBOpponentModel


class ExpectationCOMBOpponentModel(AbstractCOMBOpponentModel):
    """
        **Expectation COMB opponent model (COMB-E)**:
            It assumes that the opponent tends to lower its expectation of agreement utility over time. Therefore, the
            likelihood function compares the utility of the latest bid with the expected utility of the previous bids.
            Any increase, or any decrease exceeding the decrease tolerance, is penalized. Since the utility function is
            linear additive, the expected utility of the previous bids is equal to the utility of the expected bid.
            [Chang2024]_

        .. [Chang2024] Chang, S., Fujita, K. (2024). COMB: Scalable Concession-Driven Opponent Models Using Bayesian Learning for Preference Learning in Bilateral Multi-Issue Automated Negotiation. Group Decision and Negotiation 33, 1143–1190. <https://doi.org/10.1007/s10726-024-09889-7>
    """

    @property
    def name(self) -> str:
        return "Expectation COMB Opponent Model"

    def likelihood(self, utility_functions: np.ndarray) -> np.ndarray:
        delta = utility_functions @ (self.bids[-1] - self.bids[:-1].mean(axis=0))

        return self.normal_distribution(self.tolerated(delta))
