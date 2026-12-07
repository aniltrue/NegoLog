"""Domain generation (template profiles and rejection sampling), previews and catalog updates preserve saved inputs."""
import importlib
import itertools
import json
import random
import xml.etree.ElementTree as ElementTree
import runpy
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from matplotlib.figure import Figure

from api import create_app
from api.routes import system as system_routes
from api.schemas.common import MAX_DOMAIN_SIZE, MAX_GENERATED_DOMAINS
import domain_generator
from domain_generator import DomainGenerator as generator, utils
from domain_generator import BundleModel, CatalogManager, DomainGenerationError, GeneratorConfig, \
    NamespaceConflictError, PLATFORMS, RequestModel, convert_domain, generate_converted_bundle, \
    generate_domain_bundle, load_domain_bundle, load_generator_config
from domain_generator.PreferenceGenerator import generate_profile, get_name
from domain_generator.RejectionSampling import constraint_error, sample_profiles
from nenv import Bid, BidSpace, Preference, domain_folder, domain_loader

bundle_module = importlib.import_module("domain_generator.DomainBundle")  # Not the function of the package


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    """Isolate domain storage and replace plotting with a deterministic image."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(Figure, "savefig", lambda self, filename, **kwargs: Path(filename).write_bytes(b"preview-png"))
    app = create_app()
    app.config.update(TESTING=True)
    return tmp_path, app.test_client()


def profile():
    """Return a minimal valid profile for domain editing."""
    return {"issueWeights": {"price": 1.}, "issues": {"price": {"low": .2, "high": 1.}}}


def create(name="1", namespace=None):
    """Generate and register one domain in the isolated catalog."""
    data = profile()
    return CatalogManager().add(generator.generate_domain, name, data["issueWeights"], data["issueWeights"],
                                data["issues"], data["issues"], namespace=namespace)


def snapshot(root):
    """Capture file contents to detect unintended storage changes."""
    return {str(path.relative_to(root)): path.read_bytes() for path in root.rglob("*") if path.is_file()}


def test_preview_never_changes_saved_domain_or_catalog(workspace):
    """Update a preview image without changing stored domain or catalog files."""
    root, client = workspace
    create()
    original = snapshot(root)
    changed = profile()
    changed["issues"]["price"]["low"] = .8
    response = client.post("/api/domains/1/preview", json={"profileA": changed, "profileB": profile()}).get_json()
    assert not response["error"]
    assert snapshot(root) == original
    image = client.get("/api/domains/1/bid-space")
    assert image.data == b"preview-png"
    assert image.headers["Cache-Control"] == "no-store"


def test_saved_edit_upserts_one_row_and_preserves_other_ids(workspace):
    """Replace a saved domain row while preserving distinct string identifiers."""
    _, client = workspace
    for name in ["0", "1", "001", "2"]:
        create(name)
    changed = profile()
    changed["issues"]["price"]["low"] = .7
    for _ in range(2):
        result = client.put("/api/domains/1", json={"profileA": changed, "profileB": profile()}).get_json()
        assert not result["error"]
    assert sorted(CatalogManager().names) == ["0", "001", "1", "2"]
    saved = json.loads(Path("domains/domain1/profileA.json").read_text())
    assert saved["issues"]["price"]["low"] == .7


def test_edited_reservation_bid_is_saved_and_loaded(workspace):
    """The reservation bid of the domain is saved into both profiles, loaded back, and validated."""
    _, client = workspace
    create()

    assert client.get("/api/domains/1/profiles").get_json()["reservationBid"] is None

    body = {"profileA": profile(), "profileB": profile(), "reservationBid": {"price": "low"}}
    result = client.put("/api/domains/1", json=body).get_json()

    assert not result["error"] and result["domains"][0]["ReservationValueA"] == pytest.approx(.2)
    assert client.get("/api/domains/1/profiles").get_json()["reservationBid"] == {"price": "low"}

    for name in ["profileA", "profileB"]:
        assert json.loads(Path(f"domains/domain1/{name}.json").read_text())["reservationBid"] == {"price": "low"}

    for invalid in [{"price": "mid"}, {"color": "low"}, {"price": 1}]:
        assert client.put("/api/domains/1", json=dict(body, reservationBid=invalid)).get_json()["error"], invalid


def test_manual_creation_and_string_id_removal_update_catalog(workspace):
    """Keep manual creation and string-identifier removal reflected in the catalog."""
    _, client = workspace
    result = client.post("/api/domains", json={"name": "10", "numberOfIssues": 1,
                                               "numberOfValuesPerIssue": {"0": 2}}).get_json()
    assert not result["error"]
    assert list(CatalogManager().read()["DomainName"]) == ["10"]
    assert not client.delete("/api/domains", json={"domainNames": ["10"]}).get_json()["error"]
    assert CatalogManager().read().empty
    assert not Path("domains/domain10").exists()


@pytest.mark.parametrize("change", ["invalid_profile", "invalid_utility", "unknown_field", "invalid_name"])
def test_rejected_edit_preserves_all_files(workspace, change):
    """Reject invalid edit requests before changing any saved files."""
    root, client = workspace
    create()
    original = snapshot(root)
    url, data = "/api/domains/1", {"profileA": profile(), "profileB": profile()}
    if change == "invalid_profile":
        data["profileB"]["issues"] = {}
    elif change == "invalid_utility":
        data["profileA"]["issues"]["price"]["low"] = "high"
    elif change == "unknown_field":
        data["save"] = True
    else:
        url = "/api/domains/..%5Cescape"
    assert client.put(url, json=data).get_json()["error"]
    assert snapshot(root) == original


def test_plot_failure_keeps_prior_domain(workspace, monkeypatch):
    """Retain the previous domain when staged plotting fails."""
    root, _ = workspace
    create()
    original = snapshot(root)

    def fail_plot(*args, **kwargs):
        """Simulate plot generation failure before replacing saved output."""
        raise OSError("plot unavailable")
    monkeypatch.setattr(Figure, "savefig", fail_plot)
    with pytest.raises(OSError, match="plot unavailable"):
        create()
    assert snapshot(root) == original
    utils.plt.close("all")


def request(name="sample", **kwargs) -> RequestModel:
    """Return a seeded domain request with feasible default constraints."""
    return RequestModel(**dict({"DomainName": name, "MinIssues": 2, "MaxIssues": 3, "MinValues": 2, "MaxValues": 4, "ReservationProfileA": .1,
                                "ReservationProfileB": .2, "MaxBalance": .05, "Seed": 1}, **kwargs))


def test_random_domain_satisfies_the_constraints(workspace):
    """The saved domain satisfies the requested opposition and balance score, and its specs match its profiles."""
    model = request()
    result = generator.generate_random_domain(model)
    specs = json.loads(Path("domains/domainsample/specs.json").read_text())

    assert model.min_opposition <= result["Opposition"] <= model.max_opposition
    assert model.min_balance <= abs(result["BalanceScore"]) <= model.max_balance
    assert result["AbsBalanceScore"] == abs(result["BalanceScore"])
    assert "NormalizedBalanceScore" not in result and "NormalizedBalanceScore" not in specs
    assert specs["NumberOfBids"] == result["Size"] == np.prod(result["IssueValues"])
    assert Path("domains/domainsample/bid_space.jpg").exists()

    saved = Preference("domains/domainsample/profileA.json")
    saved_b = Preference("domains/domainsample/profileB.json")

    # Both profiles have the common reservation bid which is the closest to the target reservation values
    assert saved.reservation_bid == saved_b.reservation_bid == specs["ReservationBid"]
    assert saved.reservation_bid == BidSpace(saved, saved_b).get_common_bid(.1, .2).bid
    assert result["ReservationValueA"] == specs["ReservationValueProfileA"] == pytest.approx(saved.reservation_value,
                                                                                           abs=1e-4)
    assert result["ReservationValueB"] == specs["ReservationValueProfileB"] == pytest.approx(saved_b.reservation_value,
                                                                                           abs=1e-4)

    assert sum(saved.issue_weights.values()) == pytest.approx(1.)
    assert max(bid.utility for bid in saved.bids) <= result["MaxUtility"] + 1e-9

    assert generator.generate_random_domain(request()) == result  # Same seed, same domain


def test_seed_does_not_change_the_global_random_generators(workspace):
    """The seed reproduces the profiles whatever the reservation values are, without seeding the global generators."""
    random.seed(5)
    np.random.seed(5)
    expected = random.random(), np.random.random()

    random.seed(5)
    np.random.seed(5)
    generator.generate_random_domain(request(Seed=3))
    profiles = Preference("domains/domainsample/profileA.json"), Preference("domains/domainsample/profileB.json")

    assert (random.random(), np.random.random()) == expected

    generator.generate_random_domain(request(Seed=3, ReservationProfileA=.6, ReservationProfileB=None))
    saved = Preference("domains/domainsample/profileA.json"), Preference("domains/domainsample/profileB.json")

    for old, new in zip(profiles, saved):
        assert old.issue_weights == new.issue_weights and old.value_weights == new.value_weights


def test_description_is_saved_and_kept(workspace):
    """The description is in specs.json and the last column of the catalog, and saving the profiles keeps it."""
    _, client = workspace
    row = CatalogManager().add(generator.generate_random_domain, request(Description="Small sample domain."))

    assert list(row)[-1] == "Description" and list(CatalogManager().read().columns)[-1] == "Description"
    assert json.loads(Path("domains/domainsample/specs.json").read_text())["Description"] == "Small sample domain."

    result = client.put("/api/domains/sample", json={"profileA": profile(), "profileB": profile()}).get_json()

    assert result["domains"][0]["Description"] == "Small sample domain."
    assert client.get("/api/domains").get_json()["domains"][0]["Description"] == "Small sample domain."

    create("other")  # No description

    assert client.get("/api/domains").get_json()["domains"][1]["Description"] is None


@pytest.mark.parametrize("reservation", [(None, None), (.3, None)])
def test_random_domain_reservation_bid_is_optional(workspace, reservation):
    """Without reservation values, there is no reservation bid; a missing reservation value is ignored."""
    model = request(ReservationProfileA=reservation[0], ReservationProfileB=reservation[1])
    result = generator.generate_random_domain(model)
    saved = Preference("domains/domainsample/profileA.json")
    saved_b = Preference("domains/domainsample/profileB.json")

    if reservation[0] is None:
        assert saved.reservation_bid is None and saved_b.reservation_bid is None
        assert result["ReservationValueA"] == result["ReservationValueB"] == 0.
    else:
        assert saved.reservation_bid == saved_b.reservation_bid == BidSpace(saved, saved_b).get_common_bid(.3, None).bid


def test_failed_generation_raises_and_preserves_domain(workspace):
    """Raise a DomainGenerationError after the maximum samples without replacing the stored domain."""
    root, _ = workspace
    create("sample")
    original = snapshot(root)

    with pytest.raises(DomainGenerationError, match="2 samples"):
        generator.generate_random_domain(request(MinOpposition=.99, MaxOpposition=1., MaxSamples=2))

    assert snapshot(root) == original


def test_template_profiles_are_normalized():
    """With noise, the issue weights are nonnegative and sum to 1; the best value of each issue has the utility 1, or the
    maximum of the utility range if it is given."""
    rng = np.random.default_rng(0)

    for inverse in [False, True]:
        for _ in range(20):
            for utility_range, maximum in [((None, None), 1.), ((.2, .9), .9)]:
                profile = generate_profile([2, 3, 4], inverse, .5, *utility_range, True, rng)

                # As in the previous generator, a tiny issue weight can be rounded to 0 (hundredths)
                assert all(weight >= 0. for weight in profile.issue_weights.values())
                assert round(sum(profile.issue_weights.values()), 10) == 1.

                for issue in profile.issues:
                    values = list(profile.value_weights[issue].values())

                    if len(set(values)) == 1:  # As in the previous generator, equal utilities are not normalized
                        continue

                    assert all(0. <= value <= maximum + 1e-9 for value in values)
                    assert max(values) == pytest.approx(maximum)

                    if utility_range[0] is not None:
                        assert min(values) == pytest.approx(.2)


def test_saved_profiles_and_specs_describe_same_utilities(workspace):
    """Match saved profile utilities to the reported domain statistics."""
    raw = {"price": {"low": 2., "high": 4.}}
    result = generator.generate_domain("scaled", {"price": 1.}, {"price": 1.}, raw, raw)
    saved = Preference("domains/domainscaled/profileA.json")
    assert max(bid.utility for bid in saved.bids) == result["MaxUtility"]
    assert min(bid.utility for bid in saved.bids) == result["MinUtility"]


def test_conflict_level_and_balance_values_are_saved_and_served(workspace):
    """The conflict level and the MiCRO balance values of the bid space are in specs.json, the catalog and the Web
    API; a domain saved before these measures is served without them."""
    _, client = workspace
    a = {"issueWeights": {"price": 1.}, "issues": {"price": {"low": 1., "mid": .6, "high": 0.}}}
    b = {"issueWeights": {"price": 1.}, "issues": {"price": {"low": 0., "mid": .6, "high": 1.}}}
    result = CatalogManager().add(generator.generate_domain, "1", a["issueWeights"], b["issueWeights"], a["issues"],
                                  b["issues"])
    specs = json.loads(Path("domains/domain1/specs.json").read_text())
    space = BidSpace(Preference("domains/domain1/profileA.json"), Preference("domains/domain1/profileB.json"))

    assert result["ConflictLevel"] == specs["ConflictLevel"] == round(space.calculate_conflict_level(), 4) == 1.
    assert (result["BalanceValueA"], result["BalanceValueB"]) == (specs["BalanceValue_A"], specs["BalanceValue_B"])         == space.calculate_balance_values() == (.6, .6)
    assert result["BalanceSimilarity"] == specs["BalanceSimilarity"] == 0.
    assert CatalogManager().read().iloc[0]["ConflictLevel"] == 1.

    row = client.get("/api/domains").get_json()["domains"][0]
    served = client.get("/api/domains/1/profiles").get_json()["specs"]

    assert (row["ConflictLevel"], row["BalanceValueA"], row["BalanceSimilarity"]) == ("1.000", "0.600", "0.000")
    assert (served["ConflictLevel"], served["BalanceValueB"], served["BalanceSimilarity"]) == (1., .6, 0.)

    catalog = CatalogManager()  # A domain saved before these measures
    catalog.write(catalog.read().drop(columns=["ConflictLevel", "BalanceValueA", "BalanceValueB",
                                               "BalanceSimilarity"]))
    Path("domains/domain1/specs.json").write_text(json.dumps({k: v for k, v in specs.items()
                                                             if k not in {"ConflictLevel", "BalanceSimilarity"}}))

    assert client.get("/api/domains").get_json()["domains"][0]["ConflictLevel"] == "-"
    assert client.get("/api/domains/1/profiles").get_json()["specs"]["ConflictLevel"] is None


def test_random_domain_form_accepts_strings_and_rejects_invalid_requests(workspace):
    """Accept the numeric strings of the browser form, and refuse the requests that the generator cannot satisfy."""
    _, client = workspace
    config = {"DomainName": "browser", "numberOfDomains": "2", "MinIssues": "2", "MaxIssues": "3", "MinValues": "2",
              "MaxValues": "4", "MaxSize": "64", "MaxBalance": "0.05",
              "ReservationProfileA": "0.1", "ReservationProfileB": "0.2", "Seed": "1",
              "MinUtility": None, "MaxUtility": None, "MaxSamples": "200"}  # Empty range as null
    result = client.post("/api/domains/generate", json=config).get_json()

    assert not result["error"], result
    assert [domain["RealName"] for domain in result["domains"]] == ["browser1", "browser2"]
    assert all(0. <= result["domains"][0][key] <= 1. for key in ["ReservationValueA", "ReservationValueB"])
    assert sorted(CatalogManager().read()["DomainName"]) == ["browser1", "browser2"]

    for change in [{"numberOfDomains": MAX_GENERATED_DOMAINS + 1}, {"MaxSize": MAX_DOMAIN_SIZE + 1},
                   {"MinSize": 100, "MaxSize": 10}, {"MinIssues": 0}, {"MaxValues": 27}, {"MinUtility": .2},
                   {"MinOpposition": .8, "MaxOpposition": .2}, {"MinUtility": .5, "MaxUtility": .5},
                   {"Seed": -1}, {"DomainName": "a/b"}, {"MaxSamples": 0}, {"unknown": 1}]:
        assert client.post("/api/domains/generate", json=dict(config, **change)).get_json()["error"], change

    failed = client.post("/api/domains/generate", json=dict(config, MinOpposition=.99, MaxOpposition=1.,
                                                             MaxSamples=1)).get_json()

    assert failed["error"] and "samples" in failed["errorMessage"]
    assert not client.application.extensions["negolog"].domain_jobs


@pytest.mark.parametrize("request_path", ["/api/domains", "/api/domains/1"])
def test_domain_change_rolls_back_if_catalog_cannot_be_written(workspace, monkeypatch, request_path):
    """Keep the domain folders and the catalog when writing the catalog fails."""
    root, client = workspace
    create()
    original = snapshot(root)

    def fail_write(*args, **kwargs):
        """Simulate a catalog write failure before publishing the domain change."""
        raise OSError("catalog unavailable")
    monkeypatch.setattr(CatalogManager, "write", fail_write)
    changed = profile()
    changed["issues"]["price"]["low"] = .9
    if request_path == "/api/domains":
        response = client.delete(request_path, json={"domainNames": ["1"]})
    else:
        response = client.put(request_path, json={"profileA": changed, "profileB": profile()})
    assert response.get_json()["error"]
    assert snapshot(root) == original


def test_saved_edit_rolls_back_if_catalog_publication_fails(workspace, monkeypatch):
    """Restore the previous folder when the final catalog rename fails."""
    root, client = workspace
    create()
    original = snapshot(root)
    replace = Path.replace

    def fail_catalog_replace(source, target):
        """Simulate failure when replacing the staged domain catalog workbook."""
        if Path(target) == Path("domains/catalog.xlsx"):
            raise OSError("catalog locked")
        return replace(source, target)
    monkeypatch.setattr(Path, "replace", fail_catalog_replace)
    changed = profile()
    changed["issues"]["price"]["low"] = .9
    result = client.put("/api/domains/1", json={"profileA": changed, "profileB": profile()}).get_json()
    assert result["error"]
    assert snapshot(root) == original


def test_manual_domain_requires_a_value_count_for_every_issue(workspace):
    """Name the missing issue instead of leaking a KeyError."""
    _, client = workspace
    result = client.post("/api/domains", json={"name": "m", "numberOfIssues": 2,
                                                 "numberOfValuesPerIssue": {"1": 3}}).get_json()
    assert result["error"] and "issue 1" in result["errorMessage"]
    assert not Path("domains/domainm").exists()


def test_open_folder_is_limited_to_domain_and_result_folders(workspace, monkeypatch):
    """Refuse to open arbitrary paths."""
    _, client = workspace
    opened = []
    monkeypatch.setattr(system_routes, "open_folder", opened.append)
    create("7")
    Path("results").mkdir()
    assert client.post("/api/folders/open", json={"path": "domains/domain7"}).get_json()["error"] is False
    assert client.post("/api/folders/open", json={"path": "results"}).get_json()["error"] is False
    assert len(opened) == 2
    for path in ["..", "domains/../app.py", str(Path.cwd().anchor)]:
        assert client.post("/api/folders/open", json={"path": path}).get_json()["error"], path
    assert client.post("/api/folders/open", data="not json").get_json()["error"]
    assert len(opened) == 2


def test_catalog_adds_replaces_and_removes_domains(workspace):
    """Replace a domain with the same name, keep the leading zeros, and ignore the unknown names on removal."""
    create("01")
    create("1")
    create("01")

    assert sorted(CatalogManager().names) == ["01", "1"]
    assert CatalogManager().folder("01") == Path("domains/domain01")

    CatalogManager().remove(["01", "unknown"])

    assert CatalogManager().names == ["1"]
    assert not Path("domains/domain01").exists() and Path("domains/domain1").exists()


@pytest.mark.parametrize("name", ["", " ", ".", "..", "a/b", "a\\b", "a:b", True, 1.5, None])
def test_invalid_domain_names_are_rejected(name):
    """Refuse the names that cannot be used as a folder name."""
    with pytest.raises(ValueError):
        CatalogManager.domain_name(name)


def test_domain_name_accepts_strings_and_integers():
    """Strip the string names and convert the integer names."""
    assert CatalogManager.domain_name(" Example ") == "Example"
    assert CatalogManager.domain_name(7) == "7"


@pytest.mark.parametrize("change", ["different_issues", "different_values", "missing_weight", "negative_weight",
                                    "no_issue"])
def test_generate_domain_rejects_inconsistent_profiles(workspace, change):
    """Both profiles must have the same issues and values, a weight for each issue and nonnegative weights."""
    weights_a, weights_b = {"price": .5, "color": .5}, {"price": .5, "color": .5}
    issues_a = {"price": {"low": 0., "high": 1.}, "color": {"red": 1., "blue": .5}}
    issues_b = {"price": {"low": 1., "high": 0.}, "color": {"red": .5, "blue": 1.}}

    if change == "different_issues":
        issues_b = {"price": issues_b["price"], "size": issues_b["color"]}
    elif change == "different_values":
        issues_b["color"] = {"red": .5, "green": 1.}
    elif change == "missing_weight":
        weights_a = {"price": 1.}
    elif change == "negative_weight":
        issues_b["price"]["low"] = -1.
    else:
        weights_a, weights_b, issues_a, issues_b = {}, {}, {}, {}

    with pytest.raises(ValueError):
        generator.generate_domain("invalid", weights_a, weights_b, issues_a, issues_b)

    assert not Path("domains/domaininvalid").exists()


def test_generate_domain_saves_the_given_profiles(workspace):
    """Save the given profiles, and add the domain to the catalog only via the catalog manager."""
    weights_a, weights_b = {"price": .7, "color": .3}, {"price": .4, "color": .6}
    issues_a = {"price": {"low": 0., "high": 1.}, "color": {"red": 1., "blue": .5}}
    issues_b = {"price": {"low": 1., "high": 0.}, "color": {"red": .5, "blue": 1.}}

    reservation_bid = {"price": "high", "color": "red"}
    row = generator.generate_domain("given", weights_a, weights_b, issues_a, issues_b, reservation_bid)
    folder = Path("domains/domaingiven")

    assert CatalogManager().read().empty  # Not added to the catalog
    assert {path.name for path in folder.iterdir()} == {"profileA.json", "profileB.json", "specs.json",
                                                        "bid_space.jpg"}
    assert row["DomainName"] == "given" and row["Size"] == 4 and row["IssueValues"] == [2, 2]

    saved = Preference(str(folder / "profileB.json"))

    assert saved.reservation_bid == reservation_bid and saved.reservation_value == pytest.approx(.6 * .5)
    assert row["ReservationValueA"] == pytest.approx(.7 + .3) and row["ReservationValueB"] == pytest.approx(.3)
    assert json.loads((folder / "specs.json").read_text())["ReservationBid"] == reservation_bid
    assert {issue.name: weight for issue, weight in saved.issue_weights.items()} == pytest.approx(weights_b)

    assert CatalogManager().add(generator.generate_domain, "given", weights_a, weights_b, issues_a, issues_b,
                                reservation_bid) == {"Namespace": None, **row}

    # Without a reservation bid, the reservation values are 0
    row = generator.generate_domain("given", weights_a, weights_b, issues_a, issues_b)

    assert row["ReservationValueA"] == row["ReservationValueB"] == 0.
    assert Preference(str(folder / "profileA.json")).reservation_bid is None

    with pytest.raises(ValueError):  # Unknown value
        generator.generate_domain("given", weights_a, weights_b, issues_a, issues_b, {"price": "mid", "color": "red"})
    assert CatalogManager().names == ["given"]


def decimal_places(number: float) -> int:
    """Number of decimal places of a float as written into the JSON files."""
    text = repr(float(number))
    return 0 if text.endswith(".0") else len(text.split(".")[1])


def test_round_weights_keeps_the_sum_and_positive_weights():
    """The rounded issue weights sum to 1 exactly, and a small positive weight does not vanish."""
    assert utils.round_weights([1, 1, 1], 4) == [.3334, .3333, .3333]
    assert utils.round_weights([1e-5, 1, 1], 2) == [.01, .49, .5]
    assert utils.round_weights([0, 0], 2) == [.5, .5]

    weights = utils.round_weights(list(np.random.default_rng(0).dirichlet([1.] * 9)), 4)

    assert round(sum(weights), 10) == 1. and max(decimal_places(weight) for weight in weights) <= 4


def test_saved_profiles_and_specs_are_rounded(workspace):
    """The profiles have at most *Decimals* decimal places, and the domain information has at most 4."""
    result = generator.generate_random_domain(request(Decimals=3))

    for file_name in ["profileA.json", "profileB.json"]:
        data = json.loads(Path("domains/domainsample", file_name).read_text())
        numbers = list(data["issueWeights"].values()) + [utility for values in data["issues"].values()
                                                         for utility in values.values()]

        assert max(decimal_places(number) for number in numbers) <= 3
        assert round(sum(data["issueWeights"].values()), 10) == 1.

    specs = json.loads(Path("domains/domainsample/specs.json").read_text())

    for key in ["Opposition", "BalanceScore", "Nash_A", "Kalai_B", "ReservationValueProfileA", "MinUtility"]:
        assert decimal_places(specs[key]) <= utils.CONFIG.metric_decimals
        assert decimal_places(result[key.replace("_", "").replace("ProfileA", "A")]) <= utils.CONFIG.metric_decimals

    # The rounded profiles are checked, so the saved domain satisfies the constraints
    model = request(Decimals=3)
    assert model.min_balance <= result["AbsBalanceScore"] <= model.max_balance

    # The given profiles are rounded to the decimal places of the settings by default
    weights, issues = {"x": 1 / 3, "y": 2 / 3}, {"x": {"a": 1 / 3, "b": 1.}, "y": {"c": .123456, "d": 1.}}
    generator.generate_domain("given", weights, weights, issues, issues)
    saved = json.loads(Path("domains/domaingiven/profileA.json").read_text())

    assert saved["issueWeights"] == {"x": .3333, "y": .6667} and saved["issues"]["y"]["c"] == .1235

    generator.generate_domain("given", weights, weights, issues, issues, decimals=2)
    saved = json.loads(Path("domains/domaingiven/profileA.json").read_text())

    assert saved["issueWeights"] == {"x": .33, "y": .67} and saved["issues"]["y"]["c"] == .12


def test_generator_settings_are_loaded_from_the_yaml_file(tmp_path):
    """The settings file gives the defaults; a missing file or setting takes its default, and invalid ones fail."""
    assert load_generator_config() == GeneratorConfig()  # The bundled file has the default settings
    assert load_generator_config(tmp_path / "missing.yaml") == GeneratorConfig()

    path = tmp_path / "config.yaml"
    path.write_text("metric_decimals: 2\nbid_space_dpi: 100\n")
    config = load_generator_config(path)

    assert config.metric_decimals == 2 and config.bid_space_dpi == 100 and config.bid_space_quality == 90

    # The decimal places of the profiles are only given by the request
    for text in ["metric_decimals: 0\n", "decimals: 4\n", "unknown: 1\n", "bid_space_quality: 100\n"]:
        path.write_text(text)

        with pytest.raises(ValueError):
            load_generator_config(path)


def test_request_model_defaults_and_constraints():
    """Fill the optional fields with their defaults and refuse the inverted ranges."""
    model = RequestModel()

    assert model.name is None and model.seed is None and model.apply_noise
    assert model.reservation_profileA is None and model.reservation_profileB is None
    assert (model.min_issues, model.max_issues, model.min_values, model.max_values) == (3, 6, 3, 6)
    assert (model.min_size, model.max_size) == (0, 100000)
    assert (model.min_opposition, model.max_opposition, model.min_balance, model.max_balance) == (0., 1., 0., .05)
    assert model.min_utility is None and model.max_utility is None and model.decimals == 4
    assert model.max_samples == 1000

    for change in [{"MinUtility": .6, "MaxUtility": .4}, {"MinUtility": .2}, {"MinOpposition": .5, "MaxOpposition": .4},
                   {"MinBalance": .5, "MaxBalance": .4}, {"MinIssues": 0}, {"MaxValues": 27},
                   {"MinIssues": 4, "MaxIssues": 3}, {"MinValues": 5, "MaxValues": 4}, {"MinSize": 10, "MaxSize": 5},
                   {"ReservationProfileA": 1.5}, {"MaxSamples": 0}, {"Decimals": 0}, {"Unknown": 1}]:
        with pytest.raises(ValueError):
            RequestModel(**change)


def test_issue_and_value_names():
    """Name the issues and values like spreadsheet columns."""
    assert [get_name("Issue", index) for index in [0, 1, 25, 26, 27, 701, 702]] == \
           ["IssueA", "IssueB", "IssueZ", "IssueAA", "IssueAB", "IssueZZ", "IssueAAA"]
    assert get_name("Value", 2) == "ValueC"

    with pytest.raises(ValueError):
        get_name("Issue", -1)


def test_profiles_without_noise_follow_the_template():
    """Without noise, the i-th issue weight is proportional to i + 1 and the j-th utility to j + 1 plus the value boost
    (divided by the maximum), and the inverse template is in the opposite order without the value boost. The weights
    and utilities are rounded to 2 decimal places."""
    sizes = [2, 3, 4]
    profile = generate_profile(sizes, False, 0., has_randomness=False)
    inverse = generate_profile(sizes, True, .5, has_randomness=False)
    boosted = generate_profile(sizes, False, .5, has_randomness=False)

    assert [len(issue.values) for issue in profile.issues] == sizes
    assert [issue.name for issue in profile.issues] == ["IssueA", "IssueB", "IssueC"]
    assert list(profile.issue_weights.values()) == pytest.approx([.17, .33, .5])
    assert list(inverse.issue_weights.values()) == pytest.approx([.5, .33, .17])
    assert profile.reservation_bid is None

    for i, issue in enumerate(profile.issues):
        utilities = np.round(np.arange(1, sizes[i] + 1) / sizes[i], 2)

        assert list(profile.value_weights[issue].values()) == pytest.approx(list(utilities))
        assert list(inverse.value_weights[issue].values()) == pytest.approx(list(utilities[::-1]))
        assert list(boosted.value_weights[issue].values()) == \
               pytest.approx(list(np.round((np.arange(1, sizes[i] + 1) + .5) / (sizes[i] + .5), 2)))

    # The utility range rescales the utilities of each issue into [minimum, maximum]
    scaled = generate_profile(sizes, False, 0., .2, .6, False)

    for issue in scaled.issues:
        values = list(scaled.value_weights[issue].values())

        assert min(values) == pytest.approx(.2) and max(values) == pytest.approx(.6)


def test_constraint_error_is_the_distance_to_the_ranges():
    """The error is 0 in the ranges, and the distance of the opposition and absolute balance score otherwise."""
    model = request(MinOpposition=.2, MaxOpposition=.4, MinBalance=.1, MaxBalance=.2)

    assert constraint_error(.3, -.15, model) == 0.
    assert constraint_error(.1, .15, model) == pytest.approx(.1)
    assert constraint_error(.5, -.3, model) == pytest.approx(.2)
    assert constraint_error(.3, .05, model) == pytest.approx(.05)


def test_random_domain_without_noise(workspace):
    """Without noise, both profiles are the same template, so the opposition is 0."""
    model = request("plain", ApplyNoise=False, MaxBalance=1.)
    result = CatalogManager().add(generator.generate_random_domain, model)

    assert result["Opposition"] == 0. and CatalogManager().names == ["plain"]


def test_sampled_domains_follow_the_structure_ranges():
    """The number of issues and the number of values of each issue are in the ranges of the request, and the seed
    determines the profiles."""
    model = request(MinIssues=2, MaxIssues=3, MinValues=3, MaxValues=4, MaxBalance=1.)

    for seed in range(5):
        profile_a, profile_b = sample_profiles(model, np.random.default_rng(seed))
        sizes = [len(issue.values) for issue in profile_a.issues]

        assert 2 <= len(sizes) <= 3 and all(3 <= size <= 4 for size in sizes)
        assert [len(issue.values) for issue in profile_b.issues] == sizes

        again_a, _ = sample_profiles(model, np.random.default_rng(seed))

        assert again_a.issue_weights == profile_a.issue_weights and again_a.value_weights == profile_a.value_weights


def test_sampled_profiles_share_the_bids():
    """Both profiles share the bids in the same order, so the utilities of the bid space match the profiles."""
    model = request(MaxBalance=1.)
    profile_a, profile_b = sample_profiles(model, np.random.default_rng(0))

    assert profile_a.bids is profile_b.bids
    assert np.array_equal(profile_a.vectorized_bids, profile_b.vectorized_bids)

    for point in BidSpace(profile_a, profile_b).bid_points:
        assert point.utility_a == pytest.approx(profile_a.get_utility(point.bid))
        assert point.utility_b == pytest.approx(profile_b.get_utility(point.bid))


def test_each_rejection_widens_the_violated_range():
    """A rejected size widens the size range by 1 bid: the size 10 is infeasible for 2 issues with 3 - 4 values (9, 12
    or 16 bids), but 9 or 12 bids are reached after the rejections."""
    model = request(MinIssues=2, MaxIssues=2, MinValues=3, MaxValues=4, MinSize=10, MaxSize=10, MaxBalance=1.)

    for seed in range(5):
        profile_a, _ = sample_profiles(model, np.random.default_rng(seed))

        assert np.prod([len(issue.values) for issue in profile_a.issues]) in (9, 12)


def test_value_boost_is_the_middle_of_the_balance_range(monkeypatch):
    """The value boost is the middle of the balance score range, or 0 if the minimum balance score is 0."""
    import domain_generator.RejectionSampling as rejection_sampling

    boosts = []
    generate_profile = rejection_sampling.generate_profile

    def spy(issue_list, inverse, value_boost, *args):
        boosts.append(value_boost)

        return generate_profile(issue_list, inverse, value_boost, *args)

    monkeypatch.setattr(rejection_sampling, "generate_profile", spy)

    for min_balance, max_balance, boost in [(0., .5, 0.), (.1, .3, .2)]:
        boosts.clear()

        with pytest.raises(DomainGenerationError):
            sample_profiles(request(MinBalance=min_balance, MaxBalance=max_balance, MinOpposition=.99, MaxSamples=2),
                            np.random.default_rng(0))

        assert boosts and all(value == pytest.approx(boost) for value in boosts)


def test_domain_generation_error_keeps_the_best_error():
    """Report the lowest error reached in the samples; the samples of an infeasible size are rejected."""
    with pytest.raises(DomainGenerationError, match="3 samples") as error:
        sample_profiles(request(MinOpposition=.99, MaxOpposition=1., MaxSamples=3), np.random.default_rng(0))

    assert 0. < error.value.best_error <= .99

    with pytest.raises(DomainGenerationError) as error:
        sample_profiles(request(MinSize=1000, MaxSize=2000, MaxSamples=5), np.random.default_rng(0))

    assert error.value.best_error == float("inf")


SMALL = {"MinIssues": 2, "MaxIssues": 3, "MinValues": 2, "MaxValues": 4}  #: Small domains


def bundle(**kwargs) -> BundleModel:
    """Return a seeded domain bundle of small domains with feasible ranges."""
    settings = {**SMALL, **kwargs.pop("settings", {})}

    return BundleModel(**dict({"prefix": "Bundle", "size_ranges": [[0, 32], [33, 64]], "opposition_ranges": [[0., 1.]],
                                "balance_ranges": [[0., .1]], "repeat": 2, "seed": 7, "settings": settings},
                              **kwargs))


def test_domain_bundle_requests_each_combination():
    """Request a domain for each combination in order, named and seeded by its order."""
    model = bundle(opposition_ranges=[[.1, .3], [.3, .5]], settings={"ReservationProfileA": .2})
    requests = model.requests()

    assert len(requests) == 2 * 2 * 2
    assert [request.name for request in requests] == [f"Bundle{index}" for index in range(1, 9)]
    assert [request.seed for request in requests] == list(range(7, 15))
    assert [(request.min_size, request.max_size, request.min_opposition, request.max_opposition)
            for request in requests[::2]] == [(0, 32, .1, .3), (0, 32, .3, .5), (33, 64, .1, .3), (33, 64, .3, .5)]
    assert all(request.reservation_profileA == .2 and request.min_balance == 0. and request.max_balance == .1
               and request.min_utility is None and request.max_utility is None and request.max_values == 4
               for request in requests)
    assert bundle(utility_ranges=[[.2, .8]]).requests()[0].min_utility == .2
    assert all(request.seed is None for request in bundle(seed=None).requests())
    assert all(request.description == "Mine" for request in bundle(settings={"Description": "Mine"}).requests())


def test_domain_bundle_retries_have_distinct_seeds():
    """Give each attempt of each domain a distinct seed, keeping the seeds of the first attempt."""
    model = bundle(max_try=3)
    seeds = [request.seed for attempt in range(3) for request in model.requests(attempt)]

    assert seeds == list(range(7, 7 + 3 * 4)) and model.requests(0)[0].seed == 7
    assert [request.name for request in model.requests(2)] == [request.name for request in model.requests(0)]
    assert bundle(seed=2 ** 32 - 1).requests(1)[0].seed == 3  # Wraps around the seed range
    assert all(request.seed is None for request in bundle(seed=None).requests(1))


def test_domain_bundle_defaults_and_constraints():
    """Fill the default ranges and refuse the invalid sizes, ranges and settings."""
    model = BundleModel()

    assert model.size_ranges == [(0, 100000)] and model.opposition_ranges == [(0., 1.)]
    assert model.balance_ranges == [(0., .05)] and model.utility_ranges == [None]
    assert model.repeat == 1 and model.seed is None and model.max_try == 3
    assert model.namespace is None and all(request.namespace is None for request in model.requests())
    assert model.prefix == "" and [request.name for request in model.requests()] == ["1"]
    assert "'" not in model.requests()[0].description and BundleModel(prefix="  ").prefix == ""

    for change in [{"size_ranges": []}, {"size_ranges": [[10, 5]]}, {"size_ranges": [[1.5, 3]]},
                   {"size_ranges": [[-1, 3]]}, {"opposition_ranges": [[.5, .4]]},
                   {"balance_ranges": [[-.1, .1]]}, {"utility_ranges": [[.5, 1.5]]}, {"utility_ranges": [[.5, .5]]},
                   {"opposition_ranges": [[.1]]}, {"opposition_ranges": []}, {"repeat": 0}, {"max_try": 0},
                   {"prefix": "a/b"}, {"namespace": "a//b"}, {"namespace": ".hidden"}, {"settings": {"MaxSize": 10}},
                   {"settings": {"Namespace": "A"}}, {"settings": {"Decimals": 0}}, {"settings": {"MinIssues": 0}},
                   {"unknown": 1}]:
        with pytest.raises(ValueError):
            bundle(**change)


def test_domain_bundle_generates_and_catalogs_the_domains(workspace, monkeypatch):
    """Add the generated domains to the catalog, and skip a domain that does not satisfy its constraints."""
    model = bundle(size_ranges=[[0, 32]], opposition_ranges=[[0., 1.], [.99, 1.]], repeat=1, max_try=2,
                   settings={"MaxSamples": 200})
    seeds = []
    generate = bundle_module.generate_random_domain
    monkeypatch.setattr(bundle_module, "generate_random_domain",
                        lambda request, **kwargs: seeds.append(request.seed) or generate(request, **kwargs))

    rows, failed = generate_domain_bundle(model, verbose=False)

    assert seeds == [7, 8, 10]  # Bundle2 is tried again with another seed

    assert [row["DomainName"] for row in rows] == ["Bundle1"] and failed == ["Bundle2"]
    assert CatalogManager().names == ["Bundle1"]
    assert Path("domains/domainBundle1/specs.json").exists() and not Path("domains/domainBundle2").exists()


def test_domain_bundle_form_generates_and_rejects_invalid_bundles(workspace, monkeypatch):
    """Generate the bundle of the browser form, report the skipped domains and refuse too many or invalid domains."""
    _, client = workspace
    config = {"prefix": "Web", "namespace": "Bundles/Web", "size_ranges": [[0, 32]],
              "opposition_ranges": [[0., 1.], [.99, 1.]], "repeat": 1, "max_try": 1, "seed": 7,
              "settings": {**SMALL, "ReservationProfileA": .2, "MaxSamples": 200}}
    result = client.post("/api/domains/bundle", json=config).get_json()

    assert not result["error"], result
    assert [domain["RealName"] for domain in result["domains"]] == ["Web1"] and result["failed"] == ["Web2"]
    assert result["domains"][0]["Namespace"] == "Bundles/Web" and CatalogManager().names == ["Web1"]

    for change in [{"size_ranges": [[0, MAX_DOMAIN_SIZE + 1]]}, {"size_ranges": [["0", "32"]]},
                   {"repeat": MAX_GENERATED_DOMAINS}, {"opposition_ranges": [[.5, .4]]}, {"settings": {"MaxSize": 10}},
                   {"prefix": "a/b"}, {"unknown": 1}]:
        assert client.post("/api/domains/bundle", json=dict(config, **change)).get_json()["error"], change

    assert not client.application.extensions["negolog"].domain_jobs


@pytest.mark.parametrize("module", ["domain_generator", "api"])
def test_domain_generator_can_be_imported_before_nenv(module):
    """Import the domain generator and the Web API without importing nenv first (e.g., via generate_domains.py)."""
    subprocess.run([sys.executable, "-c", f"import {module}"], check=True, cwd=Path(__file__).resolve().parents[1])


def test_domain_bundle_yaml_and_cli(tmp_path, monkeypatch):
    """Load the bundle from a YAML file whose values are overridden by the CLI arguments."""
    path = tmp_path / "bundle.yaml"
    path.write_text("prefix: Bundle\nsize_ranges: [[0, 100]]\nopposition_ranges: [[0.1, 0.3]]\nseed: 1\n")

    assert load_domain_bundle(path).opposition_ranges == [(.1, .3)]
    assert load_domain_bundle(path, {"size_ranges": [[0, 10], [10, 20]]}).size_ranges == [(0, 10), (10, 20)]

    received = {}
    monkeypatch.setattr(domain_generator, "generate_converted_bundle",
                        lambda model, platforms, output, root, **options:
                        received.update(model=model, platforms=platforms, output=output, root=root) or ([], []))
    arguments = ["generate_domains.py", str(path), "--prefix", "01", "--namespace", "2026/A", "--size-ranges", "[0,50]", "[50,60]",
                 "--balance-ranges", "[0.0,0.05]", "[0.05,0.1]", "--settings", "{ReservationProfileA: 0.3}",
                 "--root", "bundles"]
    monkeypatch.setattr(sys, "argv", arguments)

    runpy.run_path(str(Path(__file__).resolve().parents[1] / "generate_domains.py"), run_name="__main__")

    model = received["model"]

    assert received["root"] == "bundles" and received["platforms"] == [] and model.prefix == "01"
    assert model.size_ranges == [(0, 50), (50, 60)]
    assert model.namespace == "2026/A" and all(request.namespace == "2026/A" for request in model.requests())
    assert model.balance_ranges == [(0., .05), (.05, .1)] and model.opposition_ranges == [(.1, .3)]
    assert model.settings == {"ReservationProfileA": .3} and model.seed == 1

    # Only the other platforms: the domains are not added to the catalog (root), but converted into the output
    monkeypatch.setattr(sys, "argv", arguments + ["--platforms", "genius", "negotiator", "--output", "out"])

    runpy.run_path(str(Path(__file__).resolve().parents[1] / "generate_domains.py"), run_name="__main__")

    assert received["root"] is None and received["platforms"] == ["genius", "negotiator"]
    assert received["output"] == "out"


def test_domain_bundle_retry_succeeds_with_another_seed(workspace, monkeypatch):
    """Generate a domain in a later attempt when the first seed fails."""
    generate = bundle_module.generate_random_domain

    def flaky(request, **kwargs):
        if request.seed == 7:
            raise DomainGenerationError("No domain.", 1.)

        return generate(request, **kwargs)

    monkeypatch.setattr(bundle_module, "generate_random_domain", flaky)

    rows, failed = generate_domain_bundle(bundle(size_ranges=[[0, 32]], repeat=1), verbose=False)

    assert [row["DomainName"] for row in rows] == ["Bundle1"] and failed == []
    assert CatalogManager().names == ["Bundle1"]


def test_domain_bundle_names_continue_from_the_catalog(workspace):
    """Number the domains after the last number of the prefix in the catalog, so the existing domains are kept."""
    model = bundle(size_ranges=[[0, 32]], repeat=1)

    assert model.start(["Bundle2", "bundle7", "BundleX", "Other9", "Bundle"]) == 8
    assert model.start([]) == 1 and BundleModel().start(["3", "Bundle5", "A1"]) == 4
    assert [request.name for request in model.requests(start=8)] == ["Bundle8"]

    create("Bundle3")
    rows, failed = generate_domain_bundle(bundle(size_ranges=[[0, 32]], repeat=1, max_try=1,
                                                 settings={"MaxSamples": 200}),
                                          verbose=False)

    assert [row["DomainName"] for row in rows] == ["Bundle4"] and failed == []
    assert sorted(CatalogManager().names) == ["Bundle3", "Bundle4"]


# Namespaces

def test_namespace_folders_and_catalog(workspace):
    """Place the domains into their namespaces, add into an existing namespace and list the parent namespaces."""
    create("0")
    create("1", "A/B")
    create("2", "A/B")
    create("3", "A")

    catalog = CatalogManager()

    assert catalog.folder("1", "A/B") == Path("domains/A/B/domain1")
    assert Path("domains/A/B/domain1/profileA.json").exists() and Path("domains/A/B/domain2/profileA.json").exists()
    assert Path("domains/A/domain3").is_dir() and Path("domains/domain0").is_dir()
    assert catalog.namespaces() == ["A", "A/B"]
    assert [catalog.namespace(name) for name in ["0", "1", "2", "3", "unknown"]] == [None, "A/B", "A/B", "A", None]
    assert list(catalog.read().columns[:2]) == ["DomainName", "Namespace"]

    # The domains are found in any namespace
    assert Path(domain_folder("1")) == Path("domains/A/B/domain1") and domain_folder("unknown") is None
    assert [issue.name for issue in domain_loader("2")[0].issues] == ["price"]


@pytest.mark.parametrize("value, expected", [(None, None), ("", None), (" / ", None), ("A", "A"), (" A / B ", "A/B"),
                                             ("/A/B/", "A/B"), ("2026/Small", "2026/Small")])
def test_namespace_names_are_normalized(value, expected):
    """Strip the levels and the separators at both ends; an empty namespace is no namespace."""
    assert CatalogManager.namespace_name(value) == expected


@pytest.mark.parametrize("value", ["A//B", ".A", "A/.B", "A\\B", "A:B", "A/*", 1, True])
def test_invalid_namespaces_are_rejected(value):
    """Refuse the namespaces whose levels cannot be used as folder names."""
    with pytest.raises(ValueError):
        CatalogManager.namespace_name(value)


@pytest.mark.parametrize("existing, name, namespace", [
    (("A", None), "1", "A"),          # New namespace is a domain name
    (("A", None), "1", "A/B"),        # or its parent is a domain name
    (("1", "A/B"), "A", None),        # New domain name is a namespace
    (("1", "A/B"), "A", "C"),
    (("1", "A/B"), "a", "C"),         # Case-insensitive as in Windows
    (("X", None), "1", "domainX"),    # Namespace folder is a domain folder
    (("X", "A"), "1", "A/domainX"),
])
def test_domain_names_and_namespaces_cannot_conflict(workspace, existing, name, namespace):
    """Refuse a domain or a namespace whose name conflicts, and keep the domains and the catalog unchanged."""
    root, _ = workspace
    create(*existing)
    original = snapshot(root)

    with pytest.raises(NamespaceConflictError):
        create(name, namespace)

    assert snapshot(root) == original and not any(path.name.startswith(".") for path in Path("domains").iterdir())


def test_only_full_namespaces_conflict_with_domain_names(workspace):
    """A level of a namespace is not a namespace by itself, e.g., B of A/B, so it can be a domain name."""
    create("1", "A/B")
    create("B", "A/B")

    assert CatalogManager().namespace("B") == "A/B" and Path("domains/A/B/domainB").is_dir()


def test_replaced_domain_moves_between_namespaces_and_empty_namespaces_are_removed(workspace):
    """Move a replaced domain into its new namespace, and remove the namespaces without any domain."""
    create("1", "A/B")
    create("2", "A")
    create("1", "C")

    assert sorted(CatalogManager().names) == ["1", "2"] and CatalogManager().namespace("1") == "C"
    assert Path("domains/C/domain1").is_dir() and not Path("domains/A/B").exists() and Path("domains/A").is_dir()

    CatalogManager().remove(["2"])

    assert not Path("domains/A").exists() and CatalogManager().namespaces() == ["C"]

    CatalogManager().remove(["1"])

    assert not Path("domains/C").exists() and CatalogManager().read().empty


def test_catalog_without_namespace_column_is_read(workspace):
    """Read the catalogs before the namespaces as domains without a namespace."""
    create("1")
    catalog = CatalogManager()
    catalog.write(catalog.read().drop(columns=["Namespace"]))

    assert catalog.namespace("1") is None and catalog.namespaces() == []

    create("2", "A")

    assert catalog.read()["Namespace"].tolist() == [None, "A"]


def test_domain_bundle_uses_its_namespace(workspace):
    """Place the domains of the bundle into its namespace, and stop at a conflict."""
    model = bundle(size_ranges=[[0, 32]], repeat=1, namespace="Bundles/Small",
                   settings={"MaxSamples": 200})
    rows, failed = generate_domain_bundle(model, verbose=False)

    assert [row["Namespace"] for row in rows] == ["Bundles/Small"] and failed == []
    assert Path("domains/Bundles/Small/domainBundle1/specs.json").exists()

    with pytest.raises(NamespaceConflictError):
        generate_domain_bundle(bundle(size_ranges=[[0, 32]], repeat=1, prefix="Small", namespace="Bundle1",
                                      settings={"MaxSamples": 200}),
                               verbose=False)

    assert CatalogManager().names == ["Bundle1"]


def test_api_keeps_the_namespace_of_the_domains(workspace):
    """Create, generate, edit and show the domains in their namespaces via the API."""
    _, client = workspace

    created = client.post("/api/domains", json={"name": "manual", "namespace": "A/B", "numberOfIssues": 1,
                                                "numberOfValuesPerIssue": {"0": 2}}).get_json()

    assert not created["error"] and created["domain"]["Namespace"] == "A/B"

    generated = client.post("/api/domains/generate", json={"DomainName": "random", "Namespace": "A", "MinIssues": 2, "MaxIssues": 2,
                                                           "MaxBalance": 1., "MaxOpposition": 1., "Seed": 1,
                                                           "MaxSamples": 200}).get_json()

    assert not generated["error"], generated
    assert generated["domains"][0]["Namespace"] == "A"

    listed = {domain["RealName"]: domain["Namespace"] for domain in client.get("/api/domains").get_json()["domains"]}

    assert listed == {"manual": "A/B", "random": "A"}

    # The saved profiles are found in the namespace, and editing keeps the namespace
    profiles = client.get("/api/domains/manual/profiles").get_json()

    assert not profiles["error"] and client.get("/api/domains/manual/bid-space").status_code == 200

    body = {"profileA": profiles["profiles"]["ProfileA"], "profileB": profiles["profiles"]["ProfileB"]}

    assert not client.put("/api/domains/manual", json=body).get_json()["error"]
    assert CatalogManager().namespace("manual") == "A/B" and Path("domains/A/B/domainmanual").is_dir()

    # Conflicts and invalid namespaces are refused
    for change in [{"name": "A"}, {"namespace": "random"}, {"namespace": "A//B"}]:
        response = client.post("/api/domains", json=dict({"name": "other", "numberOfIssues": 1,
                                                          "numberOfValuesPerIssue": {"0": 2}}, **change))

        assert response.status_code == 400 and response.get_json()["error"], change

    assert not client.delete("/api/domains", json={"domainNames": ["manual", "random"]}).get_json()["error"]
    assert not Path("domains/A").exists()


def genius_utilities(path, normalize):
    """Read a Genius profile as Genius (evaluations divided by their maximum) or NegMAS (as written) calculates it."""
    root = ElementTree.parse(path).getroot()
    names, evaluations, weights = {}, {}, {}

    for issue in root.iter("issue"):
        items = {item.get("value"): float(item.get("evaluation")) for item in issue.iter("item")}
        maximum = max(items.values()) if normalize else 1.
        names[issue.get("index")] = issue.get("name")
        evaluations[issue.get("name")] = {value: (e / maximum if maximum > 1e-5 else 0.) for value, e in items.items()}

    for weight in root.iter("weight"):
        weights[names[weight.get("index")]] = float(weight.get("value"))

    return (lambda bid: sum(weights[issue] * evaluations[issue][value] for issue, value in bid.items()),
            float(root.find("reservation").get("value")))


def test_converted_domains_give_the_same_utilities_on_each_platform(workspace):
    """Each platform calculates NegoLog's utilities and reservation values from the converted domain."""
    root, _ = workspace
    issues_a = {"price": {"low": .2, "high": .8}, "color": {"red": 0., "blue": .5, "green": .25}}
    issues_b = {"price": {"low": 1., "high": 0.}, "color": {"red": .7, "blue": .1, "green": 0.}}
    generator.generate_domain("conv", {"price": .6, "color": .4}, {"price": .3, "color": .7}, issues_a, issues_b,
                              {"price": "low", "color": "blue"}, output_dir="domains")
    folder = Path("domains/domainconv")
    preferences = [Preference(str(folder / f"profile{label}.json")) for label in "AB"]
    bids = [dict(zip(["price", "color"], bid)) for bid in itertools.product(["low", "high"], ["red", "blue", "green"])]
    targets = {platform: convert_domain(folder, platform, root / "out") for platform in PLATFORMS}
    nash_point = BidSpace(*preferences).nash_point
    specials = json.loads((targets["geniusweb"] / "specials.json").read_text())

    assert specials["size"] == 6 and specials["nash"]["utility"] == pytest.approx([nash_point.utility_a,
                                                                                  nash_point.utility_b])

    for label, preference in zip("AB", preferences):
        expected = [preference.get_utility(Bid({issue: bid[issue.name] for issue in preference.issues}))
                    for bid in bids]
        calculated = [genius_utilities(targets["genius"] / f"conv_profile{label}.xml", True),
                      genius_utilities(targets["negmas"] / f"conv_profile{label}.xml", False)]

        space = json.loads((targets["geniusweb"] / f"profile{label}.json").read_text())["LinearAdditiveUtilitySpace"]
        values = {issue: utilities["DiscreteValueSetUtilities"]["valueUtilities"]
                  for issue, utilities in space["issueUtilities"].items()}
        utility = lambda bid: sum(space["issueWeights"][issue] * values[issue][value] for issue, value in bid.items())
        calculated.append((utility, utility(space["reservationBid"]["issuevalues"])))

        study = json.loads((targets["negotiator"] / "study.json").read_text())
        profile = study["human_profile" if label == "A" else "agent_profile"]
        scores = {issue: {entry["value"]: entry["score"] for entry in entries}
                  for issue, entries in profile["scores"].items()}
        calculated.append((lambda bid: sum(profile["weights"][issue] * scores[issue][value]
                                           for issue, value in bid.items()), profile["reservation"]))

        for utility, reservation in calculated:
            assert [utility(bid) for bid in bids] == pytest.approx(expected, abs=1e-12)
            assert reservation == pytest.approx(preference.reservation_value, abs=1e-12)


def test_generated_domains_are_converted_without_changing_the_catalog(workspace):
    """Domains generated for other platforms are converted from a temporary directory, not added to the catalog."""
    root, _ = workspace
    bundle = BundleModel(prefix="Conv", size_ranges=[(0, 16)], repeat=2, seed=3, opposition_ranges=[(0., 1.)],
                         balance_ranges=[(0., 1.)], settings={**SMALL, "MaxSamples": 200})

    rows, failed = generate_converted_bundle(bundle, ["genius", "negotiator"], root / "out", verbose=False)

    assert [row["DomainName"] for row in rows] == ["Conv1", "Conv2"] and failed == []
    assert not Path("domains").exists()
    assert sorted(path.name for path in (root / "out" / "genius").iterdir()) == ["Conv1", "Conv2"]
    assert (root / "out" / "negotiator" / "Conv2" / "study.json").is_file()

