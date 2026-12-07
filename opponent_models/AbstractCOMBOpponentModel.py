import math
from typing import Dict, List
from abc import abstractmethod
import numpy as np
from nenv.OpponentModel import AbstractOpponentModel
from nenv.EstimatedPreference import EstimatedPreference
from nenv.Preference import Preference
from nenv.Bid import Bid
from nenv.Issue import Issue


class AbstractCOMBOpponentModel(AbstractOpponentModel):
    """
        **Concession-driven opponent models using Bayesian learning (COMB)**:
            COMB is a scalable Bayesian learning model which assumes that the opponent concedes over time. Instead of
            assuming a specific shape for the utility function, the hypothesis space is decoupled into the parameters
            of the utility function. Each issue weight and each evaluation value has its own set of *k* evenly
            distributed hypotheses (i.e., 0, 0.1, ..., 1). When a bid is received, each parameter is updated separately
            with the Bayes' rule by combining its hypotheses with the current estimation of the other parameters. The
            weights are updated first, and they are normalized after each update. Then, the evaluation values are
            updated without normalization. [Chang2024]_

            The COMB variants differ in their likelihood functions, which must be implemented by extending this class.

        .. [Chang2024] Chang, S., Fujita, K. (2024). COMB: Scalable Concession-Driven Opponent Models Using Bayesian Learning for Preference Learning in Bilateral Multi-Issue Automated Negotiation. Group Decision and Negotiation 33, 1143–1190. <https://doi.org/10.1007/s10726-024-09889-7>
    """

    num_hypotheses: int = 11                    #: The number of hypotheses for each parameter (k)
    sigma: float = 0.25                         #: Standard deviation of the normal distribution in the likelihood functions
    gamma: float = 0.1                          #: Decrease tolerance

    issues: List[Issue]                         #: The list of issues
    value_indices: Dict[Issue, Dict[str, int]]  #: The index of each value in the flatten parameter vector
    value_issues: np.ndarray                    #: The issue index of each value in the flatten parameter vector
    hypotheses: np.ndarray                      #: Hypotheses for each parameter, i.e., [0, 0.1, ..., 1]
    weight_probs: np.ndarray                    #: Probabilities of the hypotheses for each issue weight
    evaluation_probs: np.ndarray                #: Probabilities of the hypotheses for each evaluation value
    bids: np.ndarray                            #: Received bids as one-hot encoded vectors

    def __init__(self, reference: Preference):
        super().__init__(reference)

        self.issues = reference.issues
        self.value_indices = {}

        value_issues = []

        for i, issue in enumerate(self.issues):
            self.value_indices[issue] = {}

            for value in issue.values:
                self.value_indices[issue][value] = len(value_issues)
                value_issues.append(i)

        self.value_issues = np.array(value_issues)

        self.hypotheses = np.linspace(0., 1., self.num_hypotheses)

        # Uniform prior
        self.weight_probs = np.full((len(self.issues), self.num_hypotheses), 1. / self.num_hypotheses)
        self.evaluation_probs = np.full((len(self.value_issues), self.num_hypotheses), 1. / self.num_hypotheses)

        self.bids = np.zeros((0, len(self.value_issues)))

    def update(self, bid: Bid, t: float):
        encoded_bid = np.zeros(len(self.value_issues))

        for issue, value in bid:
            encoded_bid[self.value_indices[issue][value]] = 1.

        self.bids = np.vstack([self.bids, encoded_bid])

        # Update the issue weights
        for i in range(len(self.issues)):
            weights = np.tile(self.estimated_weights(), (self.num_hypotheses, 1))
            weights[:, i] = self.hypotheses

            utility_functions = weights[:, self.value_issues] * self.estimated_evaluations()

            self.weight_probs[i] = self.bayes_rule(self.weight_probs[i], utility_functions)

        # Update the evaluation values
        for j in range(len(self.value_issues)):
            evaluations = np.tile(self.estimated_evaluations(), (self.num_hypotheses, 1))
            evaluations[:, j] = self.hypotheses

            utility_functions = self.estimated_weights()[self.value_issues] * evaluations

            self.evaluation_probs[j] = self.bayes_rule(self.evaluation_probs[j], utility_functions)

    def bayes_rule(self, probs: np.ndarray, utility_functions: np.ndarray) -> np.ndarray:
        """
            This method updates the probabilities of the hypotheses of a parameter via Bayes' rule.

            :param probs: Current probabilities of the hypotheses
            :param utility_functions: Hypothesized utility functions as flatten parameter vectors (one row for each hypothesis)
            :return: Updated probabilities
        """
        if len(self.bids) == 1:
            likelihoods = self.first_likelihood(utility_functions)
        else:
            likelihoods = self.likelihood(utility_functions)

        if likelihoods.max() == 0:  # No information
            return probs

        probs = probs * likelihoods

        if probs.sum() == 0:
            return np.full(self.num_hypotheses, 1. / self.num_hypotheses)

        return probs / probs.sum()

    def normal_distribution(self, delta: np.ndarray) -> np.ndarray:
        """
            Probability density of the normal distribution with zero mean and *sigma* standard deviation.

            :param delta: Deviations
            :return: Probability densities
        """
        return 1. / (self.sigma * math.sqrt(2. * math.pi)) * np.exp(-(delta ** 2) / (2. * self.sigma ** 2))

    def first_likelihood(self, utility_functions: np.ndarray) -> np.ndarray:
        """
            Likelihood of the first bid. The opponent is expected to start with its best bid (i.e., utility of 1).

            :param utility_functions: Hypothesized utility functions as flatten parameter vectors
            :return: Likelihood of each hypothesis
        """
        delta = np.minimum(utility_functions @ self.bids[0] - 1., 0.)

        return self.normal_distribution(delta)

    def tolerated(self, delta: np.ndarray) -> np.ndarray:
        """
            The decreases within the decrease tolerance (i.e., -gamma <= delta <= 0) are not penalized.

            :param delta: Utility differences
            :return: Utility differences to be penalized
        """
        return np.where((-self.gamma <= delta) & (delta <= 0.), 0., delta)

    @abstractmethod
    def likelihood(self, utility_functions: np.ndarray) -> np.ndarray:
        """
            Likelihood of the received bids under each hypothesized utility function.

            :param utility_functions: Hypothesized utility functions as flatten parameter vectors (one row for each hypothesis)
            :return: Likelihood of each hypothesis
        """
        pass

    def estimated_weights(self) -> np.ndarray:
        """
            Estimated issue weights: The expectation of each hypothesis set normalized to a summation of 1.

            :return: Estimated issue weights
        """
        expectations = self.weight_probs @ self.hypotheses

        return expectations / expectations.sum()

    def estimated_evaluations(self) -> np.ndarray:
        """
            Estimated evaluation values: The expectation of each hypothesis set.

            :return: Estimated evaluation values as flatten vector
        """
        return self.evaluation_probs @ self.hypotheses

    @property
    def preference(self) -> EstimatedPreference:
        weights = self.estimated_weights()
        evaluations = self.estimated_evaluations()

        for i, issue in enumerate(self.issues):
            self._pref[issue] = float(weights[i])

            for value in issue.values:
                self._pref[issue, value] = float(evaluations[self.value_indices[issue][value]])

        return self._pref
