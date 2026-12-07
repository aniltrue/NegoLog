import math
from typing import Dict, List, Tuple, Union

import numpy as np

import nenv
from .PreferenceGenerator import generate_profile
from .RequestModel import RequestModel
from .utils import round_preference

EPSILON: float = 1e-5  #: Widening of the opposition and balance score ranges after each rejection


class DomainGenerationError(ValueError):
    """
        **Domain generation error**:
            Raised when no domain satisfies the requested constraints within the maximum number of samples.
    """
    best_error: float           #: The lowest error that is reached

    def __init__(self, message: str, best_error: float):
        """
            Constructor

            :param message: Error message
            :param best_error: The lowest error that is reached
        """
        super().__init__(message)

        self.best_error = best_error


def constraint_error(opposition: float, balance_score: float, request: RequestModel) -> float:
    """
        The distance of the opposition and the absolute balance score to their ranges in the request. It is 0 if the
        constraints are satisfied.

        :param opposition: Opposition
        :param balance_score: Balance score
        :param request: Domain request
        :return: Error
    """
    balance_score = abs(balance_score)

    error = max(request.min_opposition - opposition, 0., opposition - request.max_opposition)
    error += max(request.min_balance - balance_score, 0., balance_score - request.max_balance)

    return float(error)


def sample_profiles(request: RequestModel,
                    rng: Union[None, np.random.Generator] = None) -> Tuple[nenv.EditablePreference,
                                                                           nenv.EditablePreference]:
    """
        Rejection sampling of the domain: In each sample, the number of issues and the number of values of each issue
        are drawn from the ranges of the request; a domain size out of its range is rejected. Then, both profiles are
        generated from the template with random noise (see *generate_profile*); the value boost is the middle of the
        balance score range, or 0 if the minimum balance score is 0. The profiles are accepted as soon as their
        opposition and absolute balance score are in their ranges. Each rejection widens the range which is not
        satisfied (in this order: the size by 1 bid, the opposition and the balance score by *EPSILON* on both sides),
        so the constraints are relaxed gradually. *DomainGenerationError* is raised after *MaxSamples* samples. The
        rounded profiles are checked since they are saved (see *RequestModel.decimals*).

        :param request: Domain request
        :param rng: Random generator. *Default*: A new generator without seed
        :return: Profile A, Profile B (sharing the bids)
    """
    rng = np.random.default_rng() if rng is None else rng

    value_boost = 0. if request.min_balance == 0 else (request.min_balance + request.max_balance) / 2.

    # The ranges are widened after each rejection
    min_size, max_size = request.min_size, request.max_size
    min_opposition, max_opposition = request.min_opposition, request.max_opposition
    min_balance, max_balance = request.min_balance, request.max_balance

    domains: Dict[Tuple[int, ...], Tuple[List[nenv.Bid], np.ndarray]] = {}  # Bids of each domain structure
    best_error = float("inf")

    for _ in range(request.max_samples):
        # Decide issues and values
        number_of_issues = int(rng.integers(request.min_issues, request.max_issues + 1))

        issue_list = [int(rng.integers(request.min_values, request.max_values + 1)) for _ in range(number_of_issues)]

        if not min_size <= math.prod(issue_list) <= max_size:
            min_size, max_size = min_size - 1, max_size + 1

            continue

        # Generate preferences
        profile_a = generate_profile(issue_list, False, value_boost, request.min_utility, request.max_utility,
                                     request.apply_noise, rng)
        profile_b = generate_profile(issue_list, False, value_boost, request.min_utility, request.max_utility,
                                     request.apply_noise, rng)

        profile_a, profile_b = (round_preference(profile_a, request.decimals),
                                round_preference(profile_b, request.decimals))

        # The bids of a domain structure are generated once and shared in the same order
        if tuple(issue_list) not in domains:
            domains[tuple(issue_list)] = (profile_a.bids, profile_a.vectorized_bids)

        for profile in (profile_a, profile_b):
            profile._bids, profile._vectorized_bids = domains[tuple(issue_list)]

        bid_space = nenv.BidSpace(profile_a, profile_b)
        opposition, balance_score = bid_space.calculate_opposition(), bid_space.calculate_balance_score()

        best_error = min(best_error, constraint_error(opposition, balance_score, request))

        if not min_opposition <= opposition <= max_opposition:
            min_opposition, max_opposition = min_opposition - EPSILON, max_opposition + EPSILON

            continue

        if not min_balance <= abs(balance_score) <= max_balance:
            min_balance, max_balance = min_balance - EPSILON, max_balance + EPSILON

            continue

        return profile_a, profile_b

    raise DomainGenerationError("No domain satisfies the size, opposition and balance score constraints in %d "
                                "samples (the lowest error: %.4f)." % (request.max_samples, best_error), best_error)
