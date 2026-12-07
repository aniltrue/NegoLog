from pathlib import Path
from typing import Dict, List, Tuple, Union

import yaml

from .BundleModel import BundleModel
from .CatalogManager import CatalogManager
from .DomainGenerator import generate_random_domain
from .RejectionSampling import DomainGenerationError


def load_domain_bundle(source: Union[str, Path, Dict], overrides: Union[None, Dict] = None) -> BundleModel:
    """
        This method loads and validates the domain bundle without mutating the input.

        :param source: Path to YAML file or bundle mapping
        :param overrides: Bundle values overriding the source (e.g., CLI arguments)
        :return: Domain bundle
    """
    if isinstance(source, (str, Path)):
        with open(source, encoding="utf-8") as stream:
            source = yaml.safe_load(stream)

    if not isinstance(source, dict):
        raise ValueError("Domain bundle must be a YAML mapping.")

    return BundleModel.model_validate({**source, **(overrides or {})})


def generate_domain_bundle(bundle: BundleModel, root: Union[str, Path] = "domains",
                           verbose: bool = True) -> Tuple[List[dict], List[str]]:
    """
        This method generates the domains of the bundle in order, and adds each of them to the catalog. The domains
        are placed into the namespace of the bundle, which is created if it does not exist. Their numbers continue from
        the last number of the prefix in the catalog, so the existing domains are kept. A domain which does not satisfy its constraints (i.e., *DomainGenerationError*) is tried again
        with another seed (see *BundleModel.requests*). After *max_try* attempts, it is skipped, so its name is left
        unused, and the others are still generated. A conflict between the domain names and the namespaces (i.e.,
        *NamespaceConflictError*) stops the generation.

        :param bundle: Domain bundle
        :param root: Directory of the domains. *Default*: *domains*
        :param verbose: Print the progress
        :return: Catalog rows of the generated domains, names of the failed domains
    """
    catalog = CatalogManager(root)
    start = bundle.start(catalog.names)
    attempts = [bundle.requests(attempt, start) for attempt in range(bundle.max_try)]  # Requests of each attempt
    total = len(attempts[0])
    rows, failed = [], []

    for index in range(total):
        for attempt in range(bundle.max_try):
            request = attempts[attempt][index]

            try:
                rows.append(catalog.add(generate_random_domain, request, namespace=request.namespace))

                if verbose:
                    print(f"[{index + 1}/{total}] {request.name}: Size={rows[-1]['Size']}, "
                          f"Opposition={rows[-1]['Opposition']}, BalanceScore={rows[-1]['BalanceScore']}")

                break
            except DomainGenerationError as error:
                if verbose:
                    print(f"[{index + 1}/{total}] {request.name} failed (attempt {attempt + 1}/{bundle.max_try}, "
                          f"seed {request.seed}): {error}")
        else:
            failed.append(request.name)

    return rows, failed
