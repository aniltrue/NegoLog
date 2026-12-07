import numpy as np
from opponent_models.AbstractCOMBOpponentModel import AbstractCOMBOpponentModel


class RegressionCOMBOpponentModel(AbstractCOMBOpponentModel):
    """
        **Regression COMB opponent model (COMB-R)**:
            It measures the trend of the bidding utility sequence via linear regression, *h(b_q) = alpha + beta * q*,
            where *q* is the order of the bid. The opponent is expected to start from its highest utility (i.e.,
            *alpha = 1*) and to have a decreasing trend (i.e., *beta <= 0*). Therefore, the likelihood function
            penalizes *alpha < 1* and *beta > 0*. To reduce the computational cost, the regression is applied on a
            sliding window of the most recent bids. [Chang2024]_

        .. [Chang2024] Chang, S., Fujita, K. (2024). COMB: Scalable Concession-Driven Opponent Models Using Bayesian Learning for Preference Learning in Bilateral Multi-Issue Automated Negotiation. Group Decision and Negotiation 33, 1143–1190. <https://doi.org/10.1007/s10726-024-09889-7>
    """

    window_size: int = 500      #: The number of the most recent bids used in the regression

    @property
    def name(self) -> str:
        return "Regression COMB Opponent Model"

    def likelihood(self, utility_functions: np.ndarray) -> np.ndarray:
        window = self.bids[-self.window_size:]
        q = np.arange(len(self.bids) - len(window) + 1, len(self.bids) + 1)

        utilities = utility_functions @ window.T     # Each row is the utility sequence of a hypothesis

        q_diff = q - q.mean()
        utility_diff = utilities - utilities.mean(axis=1, keepdims=True)

        beta = (utility_diff @ q_diff) / (q_diff @ q_diff)
        alpha = utilities.mean(axis=1) - beta * q.mean()

        delta_1 = np.minimum(alpha - 1., 0.)
        delta_2 = np.maximum(beta, 0.)

        return self.normal_distribution(np.sqrt(delta_1 ** 2 + delta_2 ** 2))
