from typing import List, Tuple

import numpy as np


class GaussianProcess:
    """
        Gaussian Process with a Matérn (:math:`\\nu = 3/2`) and a noise covariance function. The hyperparameters are
        marginalised via Bayesian Monte Carlo over the samples of their log-normal priors, as in the original
        implementation of IAMhaggler (*gp4j* library).
    """
    PRIORS: List[Tuple[int, float, float]] = [(11, 0.252, 0.5),     #: Length scale: (Sample count, mean, std. in log)
                                              (11, 0.166, 0.5),     #: Signal std.: (Sample count, mean, std. in log)
                                              (1, 0.01, 1.0)]       #: Noise std.: (Sample count, mean, std. in log)
    WIDTH_SCALER: float = 0.25                                      #: Width scaler of the sample kernel

    hyper_parameters: np.ndarray    #: All combinations of the log samples, (Length scale, signal std., noise std.)
    bmc_matrix: np.ndarray          #: Bayesian Monte Carlo matrix to calculate the weights of the samples
    train_x: np.ndarray             #: Input data
    train_y: np.ndarray             #: Output data

    def __init__(self):
        samples = []
        self.bmc_matrix = np.ones((1, 1))

        for sample_count, mean, std in self.PRIORS:
            log_mean = np.log(mean)

            if sample_count == 1:
                log_samples = np.array([log_mean])
                width = self.WIDTH_SCALER
            else:
                log_samples = np.linspace(log_mean - 2 * std, log_mean + 2 * std, sample_count)
                width = self.WIDTH_SCALER * (log_samples.max() - log_samples.min()) / (sample_count - 1)

            self.bmc_matrix = np.kron(self.bmc_matrix, self.calculate_bmc_matrix(log_samples, width, log_mean, std))
            samples.append(log_samples)

        self.hyper_parameters = np.array(np.meshgrid(*samples, indexing="ij")).reshape(len(samples), -1).T

        self.train_x = np.zeros(0)
        self.train_y = np.zeros(0)

    @staticmethod
    def calculate_bmc_matrix(log_samples: np.ndarray, width: float, log_mean: float, std: float) -> np.ndarray:
        """
            This method calculates :math:`K_S^{-1} N_S K_S^{-1}` of the given hyperparameter for Bayesian Monte Carlo.

            :param log_samples: Log samples of the hyperparameter
            :param width: Width of the sample kernel
            :param log_mean: Mean of the prior in log
            :param std: Standard deviation of the prior in log
            :return: Matrix of the hyperparameter
        """
        ks = np.exp(-0.5 * ((log_samples[:, None] - log_samples[None, :]) / width) ** 2) / (np.sqrt(2 * np.pi) * width)

        variance = std ** 2
        lambda_ = variance + width ** 2
        precision_x = lambda_ - variance ** 2 / lambda_
        precision_y = 1. / (variance - lambda_ ** 2 / variance)

        deviation = log_samples - log_mean
        ns = np.exp(-0.5 / precision_x * (deviation[:, None] ** 2 + deviation[None, :] ** 2) -
                    precision_y * deviation[:, None] * deviation[None, :])
        ns /= np.sqrt((2 * np.pi) ** 2 * lambda_ * precision_x)

        cholesky = np.linalg.cholesky(ks)

        result = np.linalg.solve(ks, ns).T
        result = np.linalg.solve(cholesky.T, result)

        return np.linalg.solve(cholesky, result)

    @staticmethod
    def matern(x1: np.ndarray, x2: np.ndarray, log_length_scale: float, log_signal: float) -> np.ndarray:
        """
            Matérn (:math:`\\nu = 3/2`) covariance function

            :param x1: First inputs
            :param x2: Second inputs
            :param log_length_scale: Length scale in log
            :param log_signal: Signal standard deviation in log
            :return: Covariance matrix
        """
        distance = np.sqrt(3) * np.abs(x1[:, None] - x2[None, :]) / np.exp(log_length_scale)

        return np.exp(2 * log_signal) * np.exp(-distance) * (1 + distance)

    def fit(self, x: np.ndarray, y: np.ndarray):
        """
            This method sets the training data.

            :param x: Input data
            :param y: Output data
            :return: Nothing
        """
        self.train_x = np.ravel(x)
        self.train_y = np.ravel(y)

    def predict(self, x: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """
            This method predicts the mean and the variance via the mixture of the Gaussian Processes of the
            hyperparameter samples, weighted by Bayesian Monte Carlo.

            :param x: Test inputs
            :return: Mean and variance of the mixture for each test input
        """
        x = np.ravel(x)
        n = len(self.train_x)

        log_likelihoods, means, variances = [], [], []

        for log_length_scale, log_signal, log_noise in self.hyper_parameters:
            covariance = self.matern(self.train_x, self.train_x, log_length_scale, log_signal) + \
                         np.exp(2 * log_noise) * np.eye(n)
            cholesky = np.linalg.cholesky(covariance)
            alpha = np.linalg.solve(cholesky.T, np.linalg.solve(cholesky, self.train_y))

            log_likelihoods.append(-0.5 * self.train_y @ alpha - np.sum(np.log(np.diag(cholesky))) -
                                   0.5 * n * np.log(2 * np.pi))

            train_test_covariance = self.matern(self.train_x, x, log_length_scale, log_signal)
            v = np.linalg.solve(cholesky, train_test_covariance)

            means.append(train_test_covariance.T @ alpha)
            variances.append(np.exp(2 * log_signal) + np.exp(2 * log_noise) - np.sum(v * v, axis=0))

        log_likelihoods = np.array(log_likelihoods)
        weights = self.bmc_matrix @ np.exp(log_likelihoods - log_likelihoods.max())
        weights /= np.sum(weights)

        means, variances = np.array(means), np.array(variances)

        mean = weights @ means

        return mean, weights @ (variances + means ** 2) - mean ** 2
