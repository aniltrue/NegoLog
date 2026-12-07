import json
import math
import re
import xml.etree.ElementTree as ElementTree
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Dict, List, Optional, Tuple, Union

import nenv
from .BundleModel import BundleModel
from .CatalogManager import CatalogManager
from .DomainBundle import generate_domain_bundle

Profile = Dict[str, Union[None, dict]]  #: Profile json of NegoLog (i.e., issueWeights, issues and reservationBid)

PLATFORMS = ("genius", "geniusweb", "negmas", "negotiator")  #: Platforms which the domains can be converted to


def read_domain(folder: Union[str, Path]) -> Tuple[str, Profile, Profile]:
    """
        This method reads the profiles of a NegoLog domain folder (i.e., *domain<name>/profileA.json* and
        *profileB.json*).

        :param folder: Domain folder
        :return: Domain name, Profile A, Profile B
    """
    folder = Path(folder)
    profiles = []

    for file_name in ["profileA.json", "profileB.json"]:
        with open(folder / file_name, encoding="utf-8") as stream:
            profiles.append(json.load(stream))

    name = folder.name[len("domain"):] if folder.name.startswith("domain") else folder.name

    return name, profiles[0], profiles[1]


def reservation_value(profile: Profile) -> float:
    """
        The reservation value of the profile, i.e., the utility of its reservation bid as in *nenv.Preference*

        :param profile: Profile json
        :return: Utility of the reservation bid, or 0 if it is not defined
    """
    bid = profile.get("reservationBid")

    if bid is None:
        return 0.

    return sum(weight * profile["issues"][issue][bid[issue]] for issue, weight in profile["issueWeights"].items())


def write_xml(root: ElementTree.Element, path: Path):
    """
        This method writes the XML file without the XML declaration and with explicit closing tags, as in the Genius
        templates.

        :param root: Root element
        :param path: Path of the file
        :return: Nothing
    """
    ElementTree.indent(root)
    ElementTree.ElementTree(root).write(path, encoding="utf-8", short_empty_elements=False)


def to_genius(name: str, profile_a: Profile, profile_b: Profile, folder: Path, **kwargs) -> List[Path]:
    """
        This method writes the domain in the XML format of Genius (Lin et al., 2014) (*<name>.xml*, *<name>_profileA.xml* and
        *<name>_profileB.xml*), which NegMAS also loads (*Scenario.load*). Genius divides the
        evaluations of each issue by their maximum, so the evaluations are written as the value utilities divided by
        their maximum, and the issue weights are multiplied by it. Hence, Genius and NegMAS calculate the same utilities
        as NegoLog; the issue weights sum to the maximum utility of the profile, i.e., to 1 only if each issue has a
        value with utility 1. The reservation value is the utility of the reservation bid, and there is no discount.

        :param name: Domain name
        :param profile_a: Profile A
        :param profile_b: Profile B
        :param folder: Output folder
        :return: Paths of the domain file and the profile files
    """
    issues = profile_a["issues"]
    domain = ElementTree.Element("negotiation_template")
    space = ElementTree.SubElement(domain, "utility_space", number_of_issues=str(len(issues)))
    objective = ElementTree.SubElement(space, "objective", index="0", etype="objective", type="objective",
                                       description="", name=name)

    for index, (issue, values) in enumerate(issues.items(), 1):
        node = ElementTree.SubElement(objective, "issue", index=str(index), etype="discrete", type="discrete",
                                      vtype="discrete", name=issue)

        for position, value in enumerate(values, 1):
            ElementTree.SubElement(node, "item", index=str(position), value=value)

    paths = [folder / f"{name}.xml"]
    write_xml(domain, paths[0])

    for label, profile in [("A", profile_a), ("B", profile_b)]:
        root = ElementTree.Element("utility_space", number_of_issues=str(len(issues)))
        objective = ElementTree.SubElement(root, "objective", index="0", etype="objective", type="objective",
                                           description="", name=name)
        weights = []

        for index, issue in enumerate(issues, 1):
            utilities = profile["issues"][issue]
            maximum = max(utilities.values())
            node = ElementTree.SubElement(objective, "issue", index=str(index), etype="discrete", type="discrete",
                                          vtype="discrete", name=issue)

            for position, value in enumerate(issues[issue], 1):
                evaluation = utilities[value] / maximum if maximum > 0 else 0.  # Genius divides by the maximum
                ElementTree.SubElement(node, "item", index=str(position), value=value, evaluation=repr(evaluation))

            weights.append(profile["issueWeights"][issue] * maximum)

        for index, weight in enumerate(weights, 1):
            ElementTree.SubElement(objective, "weight", index=str(index), value=repr(weight))

        ElementTree.SubElement(root, "discount_factor", value="1.0")
        ElementTree.SubElement(root, "reservation", value=repr(reservation_value(profile)))

        paths.append(folder / f"{name}_profile{label}.xml")
        write_xml(root, paths[-1])

    return paths


def to_geniusweb(name: str, profile_a: Profile, profile_b: Profile, folder: Path, **kwargs) -> List[Path]:
    """
        This method writes the domain in the JSON format of GeniusWeb as in its profiles server and the
        ANL templates (*<name>.json*, *profileA.json*, *profileB.json* and *specials.json*). The profiles are
        *LinearAdditiveUtilitySpace* with the domain, the same issue weights and value utilities as NegoLog, and the
        reservation bid if it is defined. The value utilities are written as *DiscreteValueSetUtilities* (GeniusWeb
        Python), or as *discreteutils* which NegMAS reads. *specials.json* has the size, the opposition, the Nash and
        Kalai bids and the Pareto frontier with the utilities as [Profile A, Profile B], as in the ANL domains.

        :param name: Domain name
        :param profile_a: Profile A
        :param profile_b: Profile B
        :param folder: Output folder
        :param value_key: *DiscreteValueSetUtilities* (default) or *discreteutils*
        :return: Paths of the domain file, the profile files and the specials file
    """
    value_key = kwargs.get("value_key") or "DiscreteValueSetUtilities"

    if re.match("[a-zA-Z0-9]+", name) is None:
        raise ValueError(f"GeniusWeb domain names must start with a letter or digit, got '{name}'.")

    for profile in [profile_a, profile_b]:
        if abs(sum(profile["issueWeights"].values()) - 1.) > 1e-3:
            raise ValueError("GeniusWeb requires the issue weights to sum to 1.")

    domain = {"name": name,
              "issuesValues": {issue: {"values": list(values)} for issue, values in profile_a["issues"].items()}}

    paths = [folder / f"{name}.json"]

    for label, profile in [("A", profile_a), ("B", profile_b)]:
        space = {"issueUtilities": {issue: {value_key: {"valueUtilities": dict(profile["issues"][issue])}}
                                    for issue in profile_a["issues"]},
                 "issueWeights": {issue: profile["issueWeights"][issue] for issue in profile_a["issues"]},
                 "domain": domain,
                 "name": f"profile{label}"}

        if profile.get("reservationBid") is not None:
            space["reservationBid"] = {"issuevalues": dict(profile["reservationBid"])}

        paths.append(folder / f"profile{label}.json")

        with open(paths[-1], "w", encoding="utf-8") as stream:
            json.dump({"LinearAdditiveUtilitySpace": space}, stream, indent=2)

    bid_space = nenv.BidSpace(nenv.EditablePreference(profile_a["issueWeights"], profile_a["issues"]),
                              nenv.EditablePreference(profile_b["issueWeights"], profile_b["issues"]))
    points = {"nash": bid_space.nash_point, "kalai": bid_space.kalai_point}
    specials = {"size": len(bid_space), "opposition": bid_space.calculate_opposition(),
                **{key: {"bid": {issue.name: value for issue, value in point.bid.content.items()},
                         "utility": [point.utility_a, point.utility_b]} for key, point in points.items()},
                "pareto_front": [{"bid": {issue.name: value for issue, value in point.bid.content.items()},
                                  "utility": [point.utility_a, point.utility_b]} for point in bid_space.pareto]}

    paths.append(folder / "specials.json")

    for path, content in [(paths[0], domain), (paths[-1], specials)]:
        with open(path, "w", encoding="utf-8") as stream:
            json.dump(content, stream, indent=2)

    return paths


def to_negotiator(name: str, profile_a: Profile, profile_b: Profile, folder: Path, **kwargs) -> List[Path]:
    """
        This method writes the domain in the formats of NEGOTIATOR (Keskin et al., IJCAI 2024): *domain.json* (domain interchange
        format), *profileA.xml* and *profileB.xml* (domain XML with a complete additive profile, importable one by
        one) and *study.json* (study configuration with the domain and the assigned human and agent profiles). The
        issue weights, value scores and reservation values are the same as NegoLog.

        :param name: Domain name
        :param profile_a: Profile A
        :param profile_b: Profile B
        :param folder: Output folder
        :param human_profile: Profile of the human in the study, *A* (default) or *B*; the other one is the agent's
        :return: Paths of the files
    """
    human_profile = kwargs.get("human_profile") or "A"
    issues = profile_a["issues"]

    for profile in [profile_a, profile_b]:  # NEGOTIATOR checks the weights at full precision
        if abs(math.fsum(profile["issueWeights"].values()) - 1.) > 1e-12:
            raise ValueError("NEGOTIATOR requires the issue weights to sum to 1.")

    domain = {"schema_version": 1, "name": name,
              "issues": [{"name": issue, "values": list(values)} for issue, values in issues.items()]}

    preferences = {}
    paths = [folder / "domain.json", folder / "profileA.xml", folder / "profileB.xml", folder / "study.json"]

    for label, profile, path in [("A", profile_a, paths[1]), ("B", profile_b, paths[2])]:
        root = ElementTree.Element("negotiation_domain")
        space = ElementTree.SubElement(root, "utility_space", domain_name=name)

        for index, (issue, values) in enumerate(issues.items(), 1):
            node = ElementTree.SubElement(space, "issue", index=str(index), name=issue)

            for position, value in enumerate(values, 1):
                ElementTree.SubElement(node, "item", index=str(position), value=value,
                                       evaluation=repr(float(profile["issues"][issue][value])))

            ElementTree.SubElement(space, "weight", index=str(index), value=repr(float(profile["issueWeights"][issue])))

        ElementTree.SubElement(space, "reservation", value=repr(float(reservation_value(profile))))
        write_xml(root, path)

        preferences[label] = {"weights": {issue: float(profile["issueWeights"][issue]) for issue in issues},
                              "scores": {issue: [{"value": value, "score": float(profile["issues"][issue][value])}
                                                 for value in values] for issue, values in issues.items()},
                              "provenance": "assigned",
                              "reservation": float(reservation_value(profile)),
                              "conversion": None}

    agent_profile = "B" if human_profile == "A" else "A"
    study = {"title": f"NegoLog domain {name}", "domain": domain, "preference_mode": "assigned",
             "human_profile": preferences[human_profile], "agent_profile": preferences[agent_profile]}

    for path, content in [(paths[0], domain), (paths[3], study)]:
        with open(path, "w", encoding="utf-8") as stream:
            json.dump(content, stream, indent=2)

    return paths


CONVERTERS = {"genius": to_genius, "geniusweb": to_geniusweb, "negmas": to_genius, "negotiator": to_negotiator}


def convert_domain(folder: Union[str, Path], platform: str, output_dir: Union[str, Path], **kwargs) -> Path:
    """
        This method converts a NegoLog domain folder into the format of the given platform, and saves it into
        *output_dir/<platform>/<name>/*. The domain must have discrete issues; both profiles have the same issues and
        values.

        :param folder: NegoLog domain folder, i.e., *domain<name>*
        :param platform: Target platform, one of *PLATFORMS*
        :param output_dir: Output directory
        :param kwargs: Options of the platform (*value_key* of GeniusWeb, *human_profile* of NEGOTIATOR)
        :return: Folder of the converted domain
    """
    if platform not in CONVERTERS:
        raise ValueError(f"Unknown platform ({platform}); it must be one of {', '.join(PLATFORMS)}.")

    name, profile_a, profile_b = read_domain(folder)
    target = Path(output_dir) / platform / name
    target.mkdir(parents=True, exist_ok=True)

    CONVERTERS[platform](name, profile_a, profile_b, target, **kwargs)

    return target


def generate_converted_bundle(bundle: BundleModel, platforms: List[str], output_dir: Union[str, Path],
                              root: Optional[Union[str, Path]] = None, verbose: bool = True,
                              **kwargs) -> Tuple[List[dict], List[str]]:
    """
        This method generates the domains of the bundle via the domain generator, then converts each of them into the
        given platforms (see *convert_domain*). The domains are generated into a temporary directory, so the NegoLog
        domains and the catalog are not changed, unless *root* is given.

        :param bundle: Domain bundle
        :param platforms: Target platforms
        :param output_dir: Output directory of the converted domains
        :param root: Directory of the NegoLog domains to keep the generated domains in. *Default*: A temporary
                     directory
        :param verbose: Print the progress
        :param kwargs: Options of the platforms (see *convert_domain*)
        :return: Catalog rows of the generated domains, names of the failed domains
    """
    with TemporaryDirectory(prefix=".negolog-domains-") as temporary:
        catalog = CatalogManager(temporary if root is None else root)
        rows, failed = generate_domain_bundle(bundle, catalog.root, verbose)

        for row in rows:
            for platform in platforms:
                convert_domain(catalog.folder(row["DomainName"], row["Namespace"]), platform, output_dir, **kwargs)

    return rows, failed
