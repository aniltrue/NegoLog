import json
import os
from io import BytesIO
from pathlib import Path
from string import ascii_uppercase
from tempfile import TemporaryDirectory

from flask import Blueprint, send_file

from domain_generator import CatalogManager, generate_domain, generate_domain_bundle, generate_random_domain
from api.responses import parse_body, respond
from api.schemas.common import Response
from api.schemas.domains import CreateDomainRequest, CreatedDomain, DomainInfo, DomainList, DomainPreview, \
    DomainProfiles, DomainSpecs, EditDomainRequest, GenerateBundleRequest, GenerateDomainsRequest, GeneratedBundle,     ProfilePair, RemoveDomainsRequest, finite
from api.state import get_state

blueprint = Blueprint("domains", __name__, url_prefix="/api/domains")


def profile_arguments(name: str, body: EditDomainRequest) -> tuple:
    """
        This method converts the edited profiles into the arguments of 'generate_domain'. The description of the saved
        domain is kept.

        :param name: Domain name
        :param body: Edited profiles
        :return: Arguments of 'generate_domain'
    """
    profile_a, profile_b = body.profile_a, body.profile_b
    catalog = CatalogManager()
    specs = catalog.folder(name, catalog.namespace(name)) / "specs.json"
    description = json.loads(specs.read_text(encoding="utf-8")).get("Description") if specs.is_file() else None

    return (name, profile_a.issue_weights, profile_b.issue_weights, profile_a.issues, profile_b.issues,
            body.reservation_bid, description)


@blueprint.get("")
def list_domains():
    """
        This method lists the domain catalog.

        :return: Domain list
    """
    return respond(DomainList(domains=[DomainInfo.from_row(row) for _, row in CatalogManager().read().iterrows()]))


@blueprint.post("")
def create_domain():
    """
        This method creates a domain with the given structure and default profiles (opposite issue weights and value
        utilities), and adds it to the catalog in the given namespace.

        :return: Created domain
    """
    body = parse_body(CreateDomainRequest)
    issues = [f"Issue{letter}" for letter in ascii_uppercase[:body.number_of_issues]]

    weights_a = {issue: index + 1 for index, issue in enumerate(issues)}
    weights_b = {issue: body.number_of_issues - index for index, issue in enumerate(issues)}
    values_a, values_b = {}, {}

    for index, issue in enumerate(issues):
        size = body.number_of_values_per_issue[str(index)]

        values_a[issue] = {f"Value{ascii_uppercase[j]}": round(1. - j / size, 3) for j in range(size)}
        values_b[issue] = {f"Value{ascii_uppercase[j]}": round((j + 1) / size, 3) for j in range(size)}

    state = get_state()

    with state.domain_operation():
        result = CatalogManager().add(generate_domain, body.name, weights_a, weights_b, values_a, values_b,
                                      namespace=body.namespace)
        state.set_preview(result["DomainName"], None)

    return respond(CreatedDomain(domain=DomainInfo.from_row(result)))


@blueprint.post("/generate")
def generate_domains():
    """
        This method generates random domains within the given constraints, and adds each of them to the catalog in the
        given namespace.

        :return: Generated domains
    """
    body = parse_body(GenerateDomainsRequest)
    state = get_state()
    domains = []

    with state.domain_operation():
        for index in range(body.number_of_domains):
            name = body.name if body.number_of_domains == 1 else f"{body.name}{index + 1}"
            seed = None if body.seed is None else body.seed + index  # Different domains with the same seed

            result = CatalogManager().add(generate_random_domain, body.model_copy(update={"name": name, "seed": seed}),
                                          namespace=body.namespace)

            state.set_preview(result["DomainName"], None)
            domains.append(DomainInfo.from_row(result))

    return respond(DomainList(domains=domains))


@blueprint.post("/bundle")
def generate_bundle():
    """
        This method generates the domains of the bundle, and adds each of them to the catalog in the namespace of the
        bundle. A domain which does not satisfy its constraints after *max_try* attempts is skipped and reported.

        :return: Generated domains and the names of the skipped domains
    """
    body = parse_body(GenerateBundleRequest)
    state = get_state()

    with state.domain_operation():
        rows, failed = generate_domain_bundle(body, verbose=False)

        for row in rows:
            state.set_preview(row["DomainName"], None)

    return respond(GeneratedBundle(domains=[DomainInfo.from_row(row) for row in rows], failed=failed))


@blueprint.delete("")
def delete_domains():
    """
        This method removes the domains from the catalog and the 'domains' directory.

        :return: Response
    """
    body = parse_body(RemoveDomainsRequest)
    state = get_state()

    with state.domain_operation():
        CatalogManager().remove(body.domain_names)

        for name in body.domain_names:
            state.set_preview(name, None)

    return respond(Response())


@blueprint.get("/<name>/profiles")
def get_profiles(name: str):
    """
        This method loads the saved profiles and specifications of a domain, and drops its unsaved preview.

        :param name: Domain name
        :return: Domain profiles
    """
    name, catalog = CatalogManager.domain_name(name), CatalogManager()
    path = catalog.folder(name, catalog.namespace(name))

    get_state().set_preview(name, None)

    if not path.is_dir():
        raise FileNotFoundError(f"Domain folder cannot be found: {path.as_posix()}/")

    profiles = {key: json.loads((path / file_name).read_text(encoding="utf-8"))
                for key, file_name in [("ProfileA", "profileA.json"), ("ProfileB", "profileB.json")]}
    specs = json.loads((path / "specs.json").read_text(encoding="utf-8"))

    return respond(DomainProfiles(profiles=ProfilePair.model_validate(profiles),
                                  reservation_bid=profiles["ProfileA"].get("reservationBid"),
                                  specs=DomainSpecs(opposition=finite(specs["Opposition"]),
                                                    balance_score=finite(specs["BalanceScore"]),
                                                    conflict_level=finite(specs.get("ConflictLevel")),
                                                    balance_value_a=finite(specs.get("BalanceValue_A")),
                                                    balance_value_b=finite(specs.get("BalanceValue_B")),
                                                    balance_similarity=finite(specs.get("BalanceSimilarity")),
                                                    number_of_bids=specs["NumberOfBids"])))


@blueprint.get("/<name>/bid-space")
def get_bid_space(name: str):
    """
        This method serves the unsaved preview or the saved bid space image of a domain without caching.

        :param name: Domain name
        :return: JPEG image
    """
    name, catalog = CatalogManager.domain_name(name), CatalogManager()
    preview = get_state().preview(name)
    path = catalog.folder(name, catalog.namespace(name)) / "bid_space.jpg"
    source = BytesIO(preview) if preview is not None else os.path.abspath(path)

    response = send_file(source, mimetype="image/jpeg", max_age=0)
    response.headers["Cache-Control"] = "no-store"

    return response


@blueprint.post("/<name>/preview")
def preview_domain(name: str):
    """
        This method calculates the bid space of the edited profiles without saving them. The image is served as the
        bid space of the domain until the profiles are loaded again.

        :param name: Domain name
        :return: Specifications of the edited profiles
    """
    name = CatalogManager.domain_name(name)
    body = parse_body(EditDomainRequest)
    state = get_state()

    with state.domain_operation(), TemporaryDirectory(prefix="negolog-preview-") as temporary:
        result = generate_domain(*profile_arguments(name, body), output_dir=temporary)
        state.set_preview(name, (Path(temporary) / ("domain" + name) / "bid_space.jpg").read_bytes())

    return respond(DomainPreview(specs=DomainSpecs(opposition=finite(result["Opposition"]),
                                                   balance_score=finite(result["BalanceScore"]),
                                                   conflict_level=finite(result["ConflictLevel"]),
                                                   balance_value_a=finite(result["BalanceValueA"]),
                                                   balance_value_b=finite(result["BalanceValueB"]),
                                                   balance_similarity=finite(result["BalanceSimilarity"]),
                                                   number_of_bids=result["Size"])))


@blueprint.put("/<name>")
def save_domain(name: str):
    """
        This method saves the edited profiles of a domain and updates its catalog row. Its namespace is kept.

        :param name: Domain name
        :return: Saved domain
    """
    name = CatalogManager.domain_name(name)
    body = parse_body(EditDomainRequest)
    state = get_state()

    with state.domain_operation():
        catalog = CatalogManager()
        result = catalog.add(generate_domain, *profile_arguments(name, body), namespace=catalog.namespace(name))
        state.set_preview(name, None)

    return respond(DomainList(domains=[DomainInfo.from_row(result)]))
