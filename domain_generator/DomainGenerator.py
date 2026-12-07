from typing import Dict, Optional

import numpy as np

import nenv
from .CatalogManager import CatalogManager
from .RejectionSampling import sample_profiles
from .RequestModel import RequestModel
from .utils import save_domain, round_preference


def generate_domain(name: str,
                    issue_weights_a: Dict[str, float],
                    issue_weights_b: Dict[str, float],
                    issues_a: Dict[str, Dict[str, float]],
                    issues_b: Dict[str, Dict[str, float]],
                    reservation_bid: Optional[Dict[str, str]] = None, description: Optional[str] = None,
                    output_dir: str = "domains",
                    decimals: int = RequestModel.model_fields["decimals"].default) -> dict:
    """
        Generate a domain from the given profiles. Use *CatalogManager.add* to add it to the catalog.

        :param name: Domain name
        :param issue_weights_a: Issue weights of Profile A
        :param issue_weights_b: Issue weights of Profile B
        :param issues_a: Value utilities of Profile A
        :param issues_b: Value utilities of Profile B
        :param reservation_bid: Reservation bid of the domain (i.e., of both profiles) as IssueName - ValueName pairs.
                                *None* (default) for no reservation bid, i.e., the reservation values are 0.
        :param description: Description of the domain, *None* (default) for no description
        :param output_dir: Output directory, *domains/* by default
        :param decimals: Decimal places of the issue weights and value utilities (the issue weights still sum to 1).
                         *Default*: The default of *RequestModel.decimals*
        :return: Catalog row of the domain
    """
    name = CatalogManager.domain_name(name)

    # Both profiles must have the same issues and values, and nonnegative weights
    structure_a = {issue: set(values) for issue, values in issues_a.items()}
    structure_b = {issue: set(values) for issue, values in issues_b.items()}

    if len(structure_a) == 0 or structure_a != structure_b or any(len(values) == 0 for values in structure_a.values()):
        raise ValueError("Both profiles must have the same issues and values.")

    for issue_weights, issues in [(issue_weights_a, issues_a), (issue_weights_b, issues_b)]:
        if issue_weights.keys() != issues.keys():
            raise ValueError("Each issue must have a weight.")

        weights = list(issue_weights.values()) + [weight for values in issues.values() for weight in values.values()]

        if any(weight < 0 for weight in weights):
            raise ValueError("Profile weights must be nonnegative.")

    preference_a = nenv.EditablePreference(issue_weights_a, issues_a, reservation_bid, True)
    preference_b = nenv.EditablePreference(issue_weights_b, issues_b, reservation_bid, True)

    preference_a, preference_b = round_preference(preference_a, decimals), round_preference(preference_b, decimals)

    return save_domain(output_dir, name, preference_a, preference_b, description)


def generate_random_domain(request: RequestModel, output_dir: str = "domains") -> dict:
    """
        Generate a random domain satisfying the constraints of the request: the number of issues and values and the
        profiles are drawn at random until the size, the opposition and the balance score satisfy the constraints (see
        *sample_profiles*); otherwise,
        *DomainGenerationError* is raised after *MaxSamples* samples. Finally, the reservation bid of the domain (i.e., of both profiles) is the common bid whose utilities are the
        closest to the reservation values of the request (see *BidSpace.get_common_bid*). A reservation value which is
        *None* is not considered; if both of them are *None*, the domain has no reservation bid. The same seed
        generates the same profiles, whatever the reservation values are. Use *CatalogManager.add* to add it to the
        catalog.

        :param request: Domain request, including its name
        :param output_dir: Output directory, *domains/* by default
        :return: Catalog row of the domain
    """
    name = CatalogManager.domain_name(request.name)

    rng = np.random.default_rng(request.seed)  # The global random generators are not changed

    # The profiles share the bids, so they are not generated again
    profile_a, profile_b = sample_profiles(request, rng)

    reservation_a, reservation_b = request.reservation_profileA, request.reservation_profileB

    if reservation_a is not None or reservation_b is not None:
        reservation_bid = nenv.BidSpace(profile_a, profile_b).get_common_bid(reservation_a, reservation_b).bid

        profile_a.set_reservation_bid(reservation_bid)
        profile_b.set_reservation_bid(reservation_bid)

    return save_domain(output_dir, name, profile_a, profile_b, request.description)
