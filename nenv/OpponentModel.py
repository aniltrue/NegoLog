from typing import Optional, Tuple, TypeVar
import numpy as np
from scipy.stats import spearmanr, kendalltau, pearsonr

from nenv.Bid import Bid
from nenv.BidSpace import BidSpace
from nenv.Preference import Preference
from nenv.EstimatedPreference import EstimatedPreference
from abc import ABC, abstractmethod


class AbstractOpponentModel(ABC):
    """
        Estimators (i.e., Opponent Model) predicts the opponent's preferences during a negotiation. Each Opponent Model
        should be a subclass of *AbstractOpponentModel*. They should generate *EstimatedPreference* object which is the
        predicted preferences of the opponent agent.

        This separated structure (from the agent strategy) enables to independently develop and evaluate preference estimators via *loggers*.

        **Methods**:
            To extend  *AbstractOpponentModel* class, following methods must be implemented
                - **name**: Each estimator must have a unique name for logging purposes.
                - **update**: This method is called when an offer is received from the opponent.
                - **preference**: This method returns the estimated preferences of the opponent as an *EstimatedPreference* object.

    """
    _pref: EstimatedPreference  # Estimated preference

    def __init__(self, reference: Preference):
        """
            Constructor

            :param reference: Reference preference to get domain information. Generally, the agent's preference is given.
        """
        self._pref = EstimatedPreference(reference)

    @property
    @abstractmethod
    def name(self) -> str:
        """
            Each Opponent Model must have a name for loggers.

            :return: Name of the Opponent Model
        """
        pass

    @abstractmethod
    def update(self, bid: Bid, t: float):
        """
            This method is called when a bid is received from the opponent to update the estimation.

            :param bid: Received bid
            :param t: Negotiation time
            :return: Nothing
        """
        pass

    @property
    def preference(self) -> EstimatedPreference:
        """
            This method returns the estimated preferences of the opponent.

            :return: Estimated Preferences of the opponent
        """
        return self._pref

    def calculate_error(self, org_pref: Preference,
                        return_rmse: bool = True,
                        return_spearman: bool = True,
                        return_kendall_tau: bool = True,
                        return_pearson: bool = True,
                        return_smape: bool = True) -> Tuple[Optional[float], Optional[float], Optional[float], Optional[float], Optional[float]]:
        """
            This method calculates the error of the estimated preferences for the performance evaluation of the opponent
            model. There metrics are used [Baarslag2013]_ [Keskin2023]_:

            - **Root Mean Squared Error (RMSE)**: The difference between real and estimated utility of all bids in that domain.

            - **Spearman**: The ranking correlation between real and estimated bid rankings in that domain.

            - **Kendall-Tau**: The ranking correlation between real and estimated bid rankings in that domain.

            - **Pearson**: The linear correlation between real and estimated utilities of all bids in that domain.

            - **Symmetric Mean Absolute Percentage Error (SMAPE)**: The relative difference between real and estimated utility of all bids in that domain, in range [0, 200].

            The utilities of all bids are calculated via matrix multiplication (see *vectorized_bids* and *weight_vector*
            in *Preference*). For the rank correlations, tied utilities receive tied ranks. If the correlations cannot be
            calculated (i.e., the real or estimated utilities are constant, or there is a single bid), they are 0.

            .. [Baarslag2013] Tim Baarslag, Mark J.C. Hendrikx, Koen V. Hindriks, and Catholijn M. Jonker. Predicting the performance of opponent models in automated negotiation. In International Joint Conferences on Web Intelligence (WI) and Intelligent Agent Technologies (IAT), 2013 IEEE/WIC/ACM, volume 2, pages 59–66, 2013.
            .. [Keskin2023] Mehmet Onur Keskin, Berk Buzcu, and Reyhan Aydoğan. Conflict-based negotiation strategy for human-agent negotiation. Applied Intelligence, 53(24):29741–29757, dec 2023.

            :param org_pref: Original preferences of the opponent to compare
            :param return_rmse: Whether RMSE will be calculated, or not
            :param return_spearman: Whether Spearman will be calculated, or not
            :param return_kendall_tau: Whether Kendall-Tau will be calculated, or not
            :param return_pearson: Whether Pearson will be calculated, or not
            :param return_smape: Whether SMAPE will be calculated, or not
            :return: The metric results (i.e., RMSE, Spearman, Kendall-Tau, Pearson and SMAPE) as a tuple
        """
        estimated_bid_space = BidSpace(org_pref, self.preference)
        real_utilities, estimated_utilities = estimated_bid_space.vectorized_utilities

        can_calculate_correlation = True
        if return_pearson or return_spearman or return_kendall_tau:
            if len(real_utilities) < 2 or len(np.unique(real_utilities)) == 1:
                can_calculate_correlation = False
            elif len(np.unique(estimated_utilities)) == 1:
                can_calculate_correlation = False

        rmse = float(np.sqrt(np.mean((real_utilities - estimated_utilities) ** 2))) if return_rmse else None

        if not can_calculate_correlation:
            spearman = 0. if return_spearman else None
            kendall = 0. if return_kendall_tau else None
            pearson = 0. if return_pearson else None
        else:
            spearman = float(spearmanr(real_utilities, estimated_utilities)[0]) if return_spearman else None
            kendall = float(kendalltau(real_utilities, estimated_utilities)[0]) if return_kendall_tau else None
            pearson = float(pearsonr(real_utilities, estimated_utilities)[0]) if return_pearson else None

        if return_smape:
            differences = np.abs(real_utilities - estimated_utilities)
            averages = (np.abs(real_utilities) + np.abs(estimated_utilities)) / 2.

            errors = np.divide(differences, averages, out=np.zeros_like(differences), where=averages > 0)

            smape = float(100. * np.mean(errors))
        else:
            smape = None

        return rmse, spearman, kendall, pearson, smape


OpponentModelClass = TypeVar('OpponentModelClass', bound=AbstractOpponentModel.__class__)
"""
    Type variable of AbstractOpponentModel class to declare a type for a variable
"""
