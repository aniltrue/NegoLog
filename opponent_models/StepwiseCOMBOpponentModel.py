import numpy as np
from opponent_models.AbstractCOMBOpponentModel import AbstractCOMBOpponentModel


class StepwiseCOMBOpponentModel(AbstractCOMBOpponentModel):
    """
        **Stepwise COMB opponent model (COMB-S)**:
            It assumes that the opponent is more likely to decrease its bidding utility at each step and less likely to
            increase it. Therefore, the likelihood function compares the utility of the latest bid with the utility of
            the previous bid. Any increase, or any decrease exceeding the decrease tolerance, is penalized. [Chang2024]_

        .. [Chang2024] Chang, S., Fujita, K. (2024). COMB: Scalable Concession-Driven Opponent Models Using Bayesian Learning for Preference Learning in Bilateral Multi-Issue Automated Negotiation. Group Decision and Negotiation 33, 1143–1190. <https://doi.org/10.1007/s10726-024-09889-7>
    """

    @property
    def name(self) -> str:
        return "Stepwise COMB Opponent Model"

    def likelihood(self, utility_functions: np.ndarray) -> np.ndarray:
        delta = utility_functions @ (self.bids[-1] - self.bids[-2])

        return self.normal_distribution(self.tolerated(delta))
