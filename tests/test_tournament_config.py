"""Tournament configuration: validation, YAML files, loading the component classes and the command line interface."""
import copy
import importlib
import os
import runpy
import sys
from pathlib import Path

import pytest
import yaml

from agents import BoulwareAgent, ConcederAgent
from domain_generator import CatalogManager
from nenv import Tournament
from nenv.PairingScheme import OneVsAll
from nenv.utils.DynamicImport import load_agent_class, load_estimator_class, load_logger_class, \
    load_pairing_scheme_class
from nenv.utils.TournamentConfig import TournamentConfig, load_tournament_config
from opponent_models import BayesianOpponentModel

tournament_module = importlib.import_module("nenv.Tournament")  # Not the Tournament class of nenv
RUN_SCRIPT = str(Path(__file__).resolve().parents[1] / "run.py")


@pytest.fixture
def configuration():
    """Valid settings with registered and full component names."""
    return {"agents": ["BoulwareAgent", "agents.ConcederAgent"], "domains": ["NoNoise_S_OppMed_BalZero_2"],
            "deadline_round": 1, "estimators": ["BayesianOpponentModel"], "loggers": [],
            "drawing_format": "matplotlib-SVG"}


def run_cli(monkeypatch, *arguments) -> dict:
    """Run the command line interface, and return the configuration given to the tournament without running it."""
    received = {}
    monkeypatch.setattr(sys, "argv", ["run.py", *arguments])
    monkeypatch.setattr(Tournament, "__init__", lambda self, config: received.update(dict(config)))
    monkeypatch.setattr(Tournament, "run", lambda self: None)

    runpy.run_path(RUN_SCRIPT, run_name="__main__")

    return received


def test_mapping_configuration_is_deep_copied_and_classes_resolve(configuration):
    """Resolve the component names without changing the given configuration."""
    original = copy.deepcopy(configuration)
    config = load_tournament_config(configuration)

    assert config.agents == [BoulwareAgent, ConcederAgent]
    assert config.estimators == [BayesianOpponentModel]
    assert config.deadline_time is None
    assert config.drawing_format == "matplotlib-SVG"
    assert configuration == original


def test_yaml_path_and_mapping_produce_the_same_configuration(tmp_path, configuration):
    """Load the same configuration from a YAML file and a mapping."""
    path = tmp_path / "settings.yaml"
    path.write_text(yaml.safe_dump(configuration), encoding="utf-8")

    assert load_tournament_config(path) == load_tournament_config(configuration)


def test_overrides_replace_configuration_values(configuration):
    """Apply the override values (e.g., CLI arguments) over the configuration."""
    config = load_tournament_config(configuration, {"deadline_round": None, "deadline_time": 2,
                                                    "drawing_format": "plotly"})

    assert config.deadline_round is None and config.deadline_time == 2
    assert config.drawing_format == "plotly"


def test_duplicated_classes_and_domains_are_removed(configuration):
    """Remove the duplicates by keeping the given order, including the same class given by different paths."""
    configuration.update({"agents": ["ConcederAgent", "BoulwareAgent", "agents.ConcederAgent"],
                          "domains": ["S_OppLow_BalZero_1", "NoNoise_S_OppMed_BalZero_2", "S_OppLow_BalZero_1"]})
    config = load_tournament_config(configuration)

    assert config.agents == [ConcederAgent, BoulwareAgent]
    assert config.domains == ["S_OppLow_BalZero_1", "NoNoise_S_OppMed_BalZero_2"]


@pytest.mark.parametrize("change", [
    {"unknown_setting": True}, {"agents": []}, {"agents": "BoulwareAgent"}, {"domains": []}, {"domains": "0"},
    {"domains": [True]}, {"domains": ["../0"]}, {"domains": ["999999"]},
    {"domains": ["NoNoise_S_OppMed_BalZero_2", "domain-that-does-not-exist"]}, {"loggers": "BidSpaceLogger"},
    {"estimators": {}}, {"drawing_format": "unknown"},
    {"deadline_round": None}, {"deadline_time": 0}, {"deadline_time": float("nan")}, {"seed": -1}, {"seed": True},
    {"repeat": "1"}, {"repeat": 0}, {"shuffle": "false"}, {"learning": "true"}, {"learning": 1}, {"result_dir": ""},
    {"n_worker": 0}, {"n_worker": 1.5}, {"n_worker": "2"}, {"continue": True, "replay": True},
])
def test_invalid_configuration_is_rejected(configuration, change):
    """Reject the invalid settings before the tournament is constructed."""
    configuration.update(change)

    with pytest.raises(ValueError):
        load_tournament_config(configuration)


@pytest.mark.parametrize("source", [None, [], 1, True, ""])
def test_nonmapping_yaml_is_rejected(tmp_path, source):
    """Reject the YAML documents which do not contain a configuration mapping."""
    path = tmp_path / "settings.yaml"
    path.write_text(yaml.safe_dump(source), encoding="utf-8")

    with pytest.raises(ValueError):
        load_tournament_config(path)


@pytest.mark.parametrize("change", [{"agents": [BoulwareAgent, object]}, {"estimators": [object]},
                                    {"continue_tournament": True, "replay": True}])
def test_direct_construction_is_validated(tmp_path, change):
    """Validate the configuration constructed directly with the classes."""
    arguments = {"agents": [BoulwareAgent, ConcederAgent], "domains": ["NoNoise_S_OppMed_BalZero_2"],
                 "deadline_round": 1, "result_dir": str(tmp_path / "results"), **change}

    with pytest.raises((TypeError, ValueError)):
        Tournament(TournamentConfig(**arguments))


@pytest.mark.parametrize("n_worker, expected", [(1, 1), (3, 3), (12, 12), (-1, 8), (-2, 7), (-4, 5), (-8, 1)])
def test_number_of_workers(tmp_path, monkeypatch, n_worker, expected):
    """-1 uses all threads of the machine, -k leaves k - 1 threads idle."""
    monkeypatch.setattr(os, "cpu_count", lambda: 8)
    config = TournamentConfig(agents=[BoulwareAgent, ConcederAgent], domains=["NoNoise_S_OppMed_BalZero_2"],
                              deadline_round=1, result_dir=str(tmp_path / "results"), n_worker=n_worker)

    assert Tournament(config).n_worker == expected


@pytest.mark.parametrize("n_worker", [-9, -100])
def test_too_many_idle_threads_use_one_worker(tmp_path, monkeypatch, n_worker):
    """At most all threads but one can be left idle; a lower n_worker warns and uses one worker."""
    monkeypatch.setattr(os, "cpu_count", lambda: 8)
    config = TournamentConfig(agents=[BoulwareAgent, ConcederAgent], domains=["NoNoise_S_OppMed_BalZero_2"],
                              deadline_round=1, result_dir=str(tmp_path / "results"), n_worker=n_worker)

    with pytest.warns(UserWarning, match="-8"):
        assert Tournament(config).n_worker == 1


# Dynamic Import

@pytest.mark.parametrize("path", ["BoulwareAgent", " BoulwareAgent ", "agents.BoulwareAgent",
                                  "agents.boulware.Boulware.BoulwareAgent"])
def test_agent_class_is_loaded_from_class_name_or_full_path(path):
    """Load the class from its name in the default module or its full path."""
    assert load_agent_class(path) is BoulwareAgent


@pytest.mark.parametrize("loader, path", [(load_agent_class, "nenv.Preference"), (load_agent_class, "builtins.len"),
                                          (load_estimator_class, "builtins.int"),
                                          (load_logger_class, "agents.BoulwareAgent"),
                                          (load_pairing_scheme_class, "nenv.logger.BidSpaceLogger")])
def test_wrong_component_types_are_rejected(loader, path):
    """Reject the classes of the wrong type and the objects which are not class."""
    with pytest.raises(TypeError, match="is not a subclass of"):
        loader(path)


# Command Line Interface

def test_cli_arguments_override_yaml_configuration(tmp_path, monkeypatch, configuration):
    """Pass the CLI arguments to the tournament over the YAML values."""
    path = tmp_path / "settings.yaml"
    path.write_text(yaml.safe_dump(configuration), encoding="utf-8")

    received = run_cli(monkeypatch, str(path), "--agents", "BoulwareAgent", "ConcederAgent", "--deadline-round", "null",
                       "--deadline-time", "3", "--repeat", "2", "--shuffle", "--result-dir", str(tmp_path / "results"))

    assert received["agents"] == [BoulwareAgent, ConcederAgent]
    assert received["deadline_round"] is None and received["deadline_time"] == 3
    assert received["repeat"] == 2 and received["shuffle"] is True
    assert received["estimators"] == [BayesianOpponentModel]


@pytest.mark.parametrize("arguments, expected", [
    (["--agents", "BoulwareAgent", "--self-negotiation"], {"self_negotiation": True, "result_dir": "results/"}),
    (["--agents", "BoulwareAgent", "ConcederAgent", "--continue"], {"continue_tournament": True}),
    (["--agents", "BoulwareAgent", "ConcederAgent", "--replay"], {"replay": True}),
    (["--agents", "BoulwareAgent", "ConcederAgent", "--learning"], {"learning": True}),
    (["--agents", "BoulwareAgent", "ConcederAgent", "--log-format", "CSV"], {"log_format": "CSV"}),
    (["--agents", "BoulwareAgent", "ConcederAgent", "--pairing-scheme", "OneVsAll"], {"pairing_scheme": OneVsAll}),
])
def test_cli_runs_without_yaml_configuration(monkeypatch, arguments, expected):
    """Configure a tournament only with the CLI arguments."""
    received = run_cli(monkeypatch, "--domains", "NoNoise_S_OppMed_BalZero_2", "--deadline-round", "1", *arguments)

    assert received["domains"] == ["NoNoise_S_OppMed_BalZero_2"] and received["deadline_round"] == 1
    assert {key: received[key] for key in expected} == expected


def test_cli_reports_invalid_configuration_with_nonzero_status(tmp_path, monkeypatch, capsys):
    """Report the invalid CLI settings with an error message and a nonzero exit status."""
    path = tmp_path / "invalid.yaml"
    path.write_text("agents: []\ndomains: [0]\n", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["run.py", str(path)])

    with pytest.raises(SystemExit) as error:
        runpy.run_path(RUN_SCRIPT, run_name="__main__")

    assert error.value.code == 1
    assert "Tournament failed:" in capsys.readouterr().err


def test_namespaces_add_all_their_domains(tmp_path, monkeypatch):
    """Add all domains of a namespace, including its sub-namespaces, together with the given domain names."""
    monkeypatch.chdir(tmp_path)

    for folder in ["domain0", "A/domain1", "A/B/domain2", "A/B/domain3", "A/B/D/domain5", "C/domain4", "C/domain6"]:
        Path("domains", folder).mkdir(parents=True)

        for file_name in ["profileA.json", "profileB.json", "specs.json"][:2 if folder == "C/domain6" else 3]:
            Path("domains", folder, file_name).write_text("{}")  # domain6 is not a domain without specs.json

    def domains(*identifiers):
        return load_tournament_config({"agents": ["BoulwareAgent", "ConcederAgent"], "domains": list(identifiers),
                                       "deadline_round": 1}).domains

    # A namespace adds its domains and the domains of all its sub-namespaces, in the order of the folders
    assert domains("A") == ["5", "2", "3", "1"]
    assert domains("A/B", "0", "/C/") == ["5", "2", "3", "0", "4"]
    assert domains("3", "A/B") == ["3", "5", "2"]  # Without duplicates
    assert domains(0, "1") == ["0", "1"]  # Domains in any namespace

    Path("domains/Empty").mkdir()

    for identifier in ["Empty", "A/C", "B", "A//B", "A\\B", "domain0", "6"]:
        with pytest.raises(ValueError):
            domains(identifier)


def test_bundled_literature_domains_are_grouped_into_namespaces(configuration):
    """A parent namespace adds its own domains and the domains of all its sub-namespaces, e.g., Human/CaSiNo."""
    def domains(*identifiers):
        return load_tournament_config(dict(configuration, domains=list(identifiers))).domains

    human = domains("Human")

    assert {"Holiday", "JobInterview", "CaSiNo_SameTop", "CraigslistBargain", "JobCandidate"} <= set(human)
    assert set(domains("Human/CaSiNo")) < set(human)
    assert {"ANAC2010_Travel", "ANAC2016_WindFarm"} <= set(domains("ANAC"))
    assert all(name.startswith("ANAC2012_") for name in domains("ANAC/2012"))
    assert domains("ANAC/2022") == ["ANAC2022_Domain%02d" % i for i in range(50)]

    CatalogManager().check(CatalogManager().read())  # The bundled catalog has no conflict


# Domain Bundle

BUNDLE = {"prefix": "Bundle", "size_ranges": [[0, 32]], "seed": 1}


def test_domains_or_bundle_must_be_given(tmp_path, configuration):
    """Accept either the domains or a bundle (mapping or YAML file); reject both or none of them."""
    path = tmp_path / "bundle.yaml"
    path.write_text(yaml.safe_dump(BUNDLE), encoding="utf-8")

    for bundle in [BUNDLE, str(path)]:
        config = load_tournament_config(dict(configuration, domains=[], bundle=bundle))

        assert config.domains == [] and config.bundle.prefix == "Bundle" and config.bundle.size_ranges == [(0, 32)]

    assert load_tournament_config(configuration).bundle is None

    for change in [{"domains": []}, {"domains": [], "bundle": None}, {"bundle": BUNDLE},
                   {"domains": [], "bundle": {"size_ranges": []}},
                   {"domains": [], "bundle": {"prefix": "a/b"}},
                   {"domains": [], "bundle": str(tmp_path / "missing.yaml")}, {"domains": [], "bundle": 1}]:
        with pytest.raises(ValueError):
            load_tournament_config(dict(configuration, **change))


def test_bundle_namespace_defaults_to_the_tournament_name(tmp_path, configuration):
    """Place the bundle into the namespace of the result directory name unless the bundle is given a namespace."""
    def namespace(bundle, result_dir="results/My_Tournament/"):
        return load_tournament_config(dict(configuration, domains=[], bundle=bundle,
                                           result_dir=result_dir)).bundle.namespace

    path = tmp_path / "bundle.yaml"
    path.write_text(yaml.safe_dump(BUNDLE), encoding="utf-8")

    assert namespace(BUNDLE) == namespace(str(path)) == "My_Tournament"
    assert namespace(BUNDLE, str(tmp_path / "A" / "B")) == "B" and namespace(BUNDLE, "results") == "results"
    assert namespace(dict(BUNDLE, namespace="Bundles/Small")) == "Bundles/Small"
    assert namespace(dict(BUNDLE, namespace=None)) is None  # Explicitly no namespace

    config = load_tournament_config(dict(configuration, domains=[], bundle=BUNDLE, result_dir="results/My_Tournament"))

    assert config.bundle.prefix == "Bundle" and config.bundle.seed == 1 and config.bundle.size_ranges == [(0, 32)]
    assert all(request.namespace == "My_Tournament" for request in config.bundle.requests())


def test_cli_gives_the_bundle(tmp_path, monkeypatch):
    """Give the bundle via the CLI as a YAML file or an inline YAML mapping, without the domains."""
    path = tmp_path / "bundle.yaml"
    path.write_text(yaml.safe_dump(BUNDLE), encoding="utf-8")

    for bundle in [str(path), "{prefix: Bundle, size_ranges: [[0, 32]], seed: 1}"]:
        received = run_cli(monkeypatch, "--agents", "BoulwareAgent", "ConcederAgent", "--deadline-round", "1",
                           "--bundle", bundle)

        assert received["domains"] == [] and received["bundle"].size_ranges == [(0, 32)] and received["bundle"].seed == 1


@pytest.mark.filterwarnings("ignore:Result directory .* is not empty")
def test_bundle_domains_are_generated_once(tmp_path, monkeypatch, configuration):
    """Generate the bundle when the tournament starts; continue and replay use the domains of the previous run."""
    calls = []

    def generate(bundle):
        calls.append(bundle)

        return [{"DomainName": "S_OppLow_BalZero_1"}, {"DomainName": "NoNoise_S_OppMed_BalZero_2"}], ["Bundle3"]

    monkeypatch.setattr(tournament_module.domain_generator, "generate_domain_bundle", generate)
    configuration.update(domains=[], bundle=BUNDLE, result_dir=str(tmp_path / "results"))

    tournament = Tournament(load_tournament_config(configuration))

    with pytest.warns(UserWarning, match="Bundle3"):
        assert tournament._prepare_output()

    assert len(calls) == 1 and calls[0].prefix == "Bundle"
    assert tournament.domains == ["S_OppLow_BalZero_1", "NoNoise_S_OppMed_BalZero_2"]
    assert tournament.config.domains == tournament.domains and tournament.config.bundle is None
    assert {domain for _, _, domain, _ in tournament.generate_combinations()} == set(tournament.domains)

    # The domains of the previous run are kept
    Path(tournament.results_path()).write_text("")  # Tournament log of the previous run

    for change in [{"continue": True}, {"replay": True}]:
        tournament = Tournament(load_tournament_config(dict(configuration, **change)))
        tournament._prepare_output()

        assert len(calls) == 1 and sorted(tournament.domains) == ["NoNoise_S_OppMed_BalZero_2", "S_OppLow_BalZero_1"]

    # Without any generated domain
    monkeypatch.setattr(tournament_module.domain_generator, "generate_domain_bundle", lambda bundle: ([], ["Bundle1"]))
    tournament = Tournament(load_tournament_config(configuration))

    with pytest.warns(UserWarning), pytest.raises(ValueError, match="No domain"):
        tournament._prepare_output()
