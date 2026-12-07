"""Web interface: catalogs, assets, the origin checks of the plugin imports and the tournament workflow."""
import re
import sys
from pathlib import Path

import pytest
import yaml

from agents import BoulwareAgent, ConcederAgent
from api import create_app
from api.routes import components as component_routes, tournaments as tournament_routes
from nenv import Tournament
from nenv.utils.DynamicImport import load_agent_class, load_estimator_class
from nenv.utils.TournamentConfig import TournamentConfig

VALID = "tournament_configurations/valid.yaml"


def new_client():
    """Web client of a new application, i.e., with an empty server state."""
    app = create_app()
    app.config.update(TESTING=True)

    return app.test_client()


def state(client):
    """Server state of the application of the client."""
    return client.application.extensions["negolog"]


@pytest.fixture
def client(monkeypatch):
    """Web client in the repository with its agents, domains and settings."""
    monkeypatch.chdir(Path(__file__).resolve().parents[1])

    return new_client()


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    """Isolated web client with one valid tournament configuration and a domain without the domain catalog."""
    monkeypatch.chdir(tmp_path)
    Path("tournament_configurations").mkdir()
    Path("domains/domain0").mkdir(parents=True)
    for file_name in ["profileA.json", "profileB.json", "specs.json"]:
        Path("domains/domain0", file_name).write_text("{}")
    Path(VALID).write_text(yaml.safe_dump({"agents": ["BoulwareAgent", "ConcederAgent"], "domains": ["0"],
                                           "deadline_round": 8}))

    return new_client()


@pytest.fixture
def plugin(tmp_path, monkeypatch):
    """Local plugin module which leaves a marker file when it is imported."""
    marker = tmp_path / "imported.txt"
    (tmp_path / "origin_probe_plugin.py").write_text(
        'from pathlib import Path\n'
        'from agents import BoulwareAgent\n'
        'Path(__file__).with_name("imported.txt").write_text("imported")\n'
        'class LocalAgent(BoulwareAgent):\n'
        '    pass\n', encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path))
    sys.modules.pop("origin_probe_plugin", None)

    yield "origin_probe_plugin.LocalAgent", marker

    sys.modules.pop("origin_probe_plugin", None)


def delayed_threads(monkeypatch):
    """Capture the background jobs, so the tests control their start time."""
    jobs = []

    class DelayedThread:
        def __init__(self, target, args, daemon):
            jobs.append(lambda: target(*args))

        def start(self):
            pass

    monkeypatch.setattr(tournament_routes.threading, "Thread", DelayedThread)

    return jobs


# Catalogs and Assets

def test_home_page_and_bundled_assets_are_served(client):
    """Serve the home page and each of its bundled scripts and styles."""
    page = client.get("/").get_data(as_text=True)
    assets = re.findall(r'(?:src|href)="(/assets/[^"]+)"', page)

    assert any(path.endswith(".js") for path in assets) and any(path.endswith(".css") for path in assets)

    for path in assets:
        with client.get(path) as response:  # Close the streamed file to avoid ResourceWarnings
            assert response.status_code == 200


def test_agent_catalog_contains_only_loadable_concrete_agents(client):
    """List the built-in agents with loadable paths; user-added agents may also be listed."""
    data = client.get("/api/agents").get_json()

    assert not data["error"] and "AbstractAgent" not in data["agents"]
    assert {"BoulwareAgent", "ConcederAgent", "HybridAgent", "MICROAgent"} <= set(data["agents"])

    for path in data["agents"].values():
        load_agent_class(path)

    # Tooltips are generated from the docstrings: every listed agent has an entry, possibly empty
    assert set(data["descriptions"]) == set(data["agents"])
    assert "Faratin1998" in data["descriptions"]["BoulwareAgent"]


def test_component_descriptions_come_from_docstrings(client):
    """Return the first docstring paragraph of every component kind, also for a component given by its path."""
    loggers = client.get("/api/loggers").get_json()["loggers"]
    assert "Kalai" in loggers["BidSpaceLogger"]["description"]

    for route, path, text in [("agents", "agents.boulware.Boulware.BoulwareAgent", "Faratin1998"),
                              ("opponent-models", "BayesianOpponentModel", "Bayes"),
                              ("pairing-schemes", "OneVsAll", "first agent")]:
        data = client.post(f"/api/{route}/check", json={"path": path}).get_json()
        assert not data["error"] and text in data["description"]

    data = client.post("/api/loggers/check", json={"path": "nenv.logger.BidSpaceLogger"}).get_json()
    assert "Kalai" in data["loggers"]["BidSpaceLogger"]["description"]


class TitledComponent:
    """
        **MyAgent by Someone**:

            It does something. [Someone2026]_

        :param x: Not a description
    """


class FieldsOnlyComponent:
    """
        :param x: Not a description
    """


class NoDocstringComponent(TitledComponent):
    pass


def test_description_is_the_first_docstring_paragraph():
    """Join a title-only paragraph with the next one; ignore Sphinx fields; never inherit the docstring of a parent."""
    assert component_routes.description(TitledComponent) == "**MyAgent by Someone**: It does something. [Someone2026]_"
    assert component_routes.description(FieldsOnlyComponent) == ""
    assert component_routes.description(NoDocstringComponent) == ""


@pytest.mark.parametrize("filename", ["agents/boulware/Boulware.py", r"agents\boulware\Boulware.py"])
def test_agent_discovery_handles_both_path_separators(client, monkeypatch, filename):
    """Discover the agents on any platform."""
    monkeypatch.setattr(component_routes.glob, "glob", lambda *args, **kwargs: [filename])
    data = client.get("/api/agents").get_json()

    assert not data["error"]
    assert data["agents"]["BoulwareAgent"] == "agents.boulware.Boulware.BoulwareAgent"


def test_agent_module_failing_to_import_does_not_hide_other_agents(client, monkeypatch):
    """Skip a user's agent module which cannot be imported, and list the other agents."""
    monkeypatch.setattr(component_routes.glob, "glob",
                        lambda *args, **kwargs: ["agents/missing/Missing.py", "agents/boulware/Boulware.py"])
    data = client.get("/api/agents").get_json()

    assert not data["error"]
    assert data["agents"] == {"BoulwareAgent": "agents.boulware.Boulware.BoulwareAgent"}


def test_user_logger_is_named_by_its_full_path_and_checks_its_dependencies(tmp_path, monkeypatch):
    """Name a user's logger by its full path with its built-in dependencies, and reject a dependency which is not a
    logger."""
    (tmp_path / "logger_probe_plugin.py").write_text(
        'from nenv import Preference\n'
        'from nenv.logger import BidSpaceLogger\n'
        'class UserLogger(BidSpaceLogger):\n'
        '    @staticmethod\n'
        '    def dependencies():\n'
        '        return frozenset([BidSpaceLogger])\n'
        'class WrongLogger(BidSpaceLogger):\n'
        '    @staticmethod\n'
        '    def dependencies():\n'
        '        return frozenset([Preference])\n', encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path))
    sys.modules.pop("logger_probe_plugin", None)

    data = new_client().post("/api/loggers/check", json={"path": "logger_probe_plugin.UserLogger"}).get_json()
    response = new_client().post("/api/loggers/check", json={"path": "logger_probe_plugin.WrongLogger"})

    sys.modules.pop("logger_probe_plugin", None)

    assert not data["error"] and data["path"] == "logger_probe_plugin.UserLogger"
    assert data["loggers"]["logger_probe_plugin.UserLogger"]["dependencies"] == ["BidSpaceLogger"]
    assert data["loggers"]["logger_probe_plugin.UserLogger"]["provides"] == ["logger_probe_plugin.UserLogger",
                                                                           "BidSpaceLogger"]
    assert response.status_code == 400 and "AbstractLogger" in response.get_json()["errorMessage"]


def test_logger_catalog_contains_dependencies(client):
    """List the dependencies of the loggers, where a subclass also provides its parent loggers."""
    data = client.get("/api/loggers").get_json()

    assert not data["error"] and "AbstractLogger" not in data["loggers"]
    assert data["loggers"]["EstimatedMoveLogger"]["dependencies"] == ["MoveAnalyzeLogger"]
    assert data["loggers"]["FinalGraphsLogger"]["dependencies"] == ["BidSpaceLogger"]
    assert data["loggers"]["BidSpaceLogger"]["dependencies"] == []
    assert data["loggers"]["DomainGraphsLogger"]["provides"] == ["DomainGraphsLogger", "FinalGraphsLogger"]


def test_logger_check_returns_logger_with_its_dependencies(client):
    """Return the checked logger together with its dependencies."""
    data = client.post("/api/loggers/check", json={"path": "nenv.logger.TournamentSummaryLogger"}).get_json()

    assert not data["error"]
    assert data["path"] == "TournamentSummaryLogger"
    assert set(data["loggers"]) == {"TournamentSummaryLogger", "BidSpaceLogger"}
    assert data["loggers"]["TournamentSummaryLogger"]["dependencies"] == ["BidSpaceLogger"]


@pytest.mark.parametrize("route", ["agents", "loggers", "opponent-models", "pairing-schemes"])
def test_path_checks_reject_wrong_component_types(client, route):
    """Reject a class of a wrong type."""
    response = client.post(f"/api/{route}/check", json={"path": "nenv.Preference"})

    assert response.status_code == 400 and response.get_json()["error"]


def test_opponent_model_catalog_contains_the_built_in_models(client):
    """List the concrete built-in opponent models with their descriptions; user-added models may also be listed."""
    data = client.get("/api/opponent-models").get_json()

    assert not data["error"] and "AbstractOpponentModel" not in data["opponent_models"]
    assert set(data["opponent_models"]) >= {"ANLFrequencyOpponentModel", "BayesianOpponentModel", "CUHKOpponentModel",
                                            "ClassicFrequencyOpponentModel", "ConflictBasedOpponentModel",
                                            "BuyogOpponentModel", "ExpectationCOMBOpponentModel",
                                            "GahboninhoOpponentModel", "GeniusWebFrequencyOpponentModel",
                                            "RegressionCOMBOpponentModel", "SmithFrequencyOpponentModel",
                                            "StepwiseCOMBOpponentModel", "WindowedFrequencyOpponentModel"}
    assert "Bayes" in data["opponent_models"]["BayesianOpponentModel"]["description"]

    for name in data["opponent_models"]:
        load_estimator_class(name)


def test_pairing_scheme_catalog_contains_the_built_in_schemes(client):
    """List the concrete built-in pairing schemes with their descriptions and the default scheme; user-added schemes
    may also be listed."""
    data = client.get("/api/pairing-schemes").get_json()

    assert not data["error"] and data["default"] == "RoundRobin"
    assert set(data["pairing_schemes"]) >= {"RoundRobin", "OneVsAll"}
    assert data["pairing_schemes"]["OneVsAll"]["name"] == "OneVsAll"
    assert "first agent" in data["pairing_schemes"]["OneVsAll"]["description"]


def test_pairing_scheme_check_accepts_class_name_and_full_path(client):
    """Validate a pairing scheme from its class name or full path."""
    for path in ["OneVsAll", "nenv.PairingScheme.OneVsAll"]:
        data = client.post("/api/pairing-schemes/check", json={"path": path}).get_json()

        assert not data["error"] and data["class_name"] == "OneVsAll" and data["path"] == path


def test_domain_and_configuration_catalogs_load(client):
    """Load the domains and the tournament configurations of the repository."""
    domains = client.get("/api/domains").get_json()
    settings = client.get("/api/configurations").get_json()

    assert not domains["error"] and domains["domains"]
    assert not settings["error"] and settings["settings"]


# Request Validation

def test_invalid_requests_are_rejected_with_a_readable_message(client):
    """Reject a non-JSON body, an unknown field and a wrong type with status 400 and a single-line message."""
    response = client.post("/api/agents/check", data="not json")

    assert response.status_code == 400
    assert response.get_json() == {"error": True, "errorMessage": "Request must contain a JSON object."}

    message = client.post("/api/agents/check", json={"path": "BoulwareAgent", "unknown": 1}).get_json()["errorMessage"]

    assert message.startswith("unknown: Extra inputs are not permitted")

    message = client.post("/api/domains", json={"name": "x", "numberOfIssues": True,
                                                "numberOfValuesPerIssue": {}}).get_json()["errorMessage"]

    assert message.startswith("numberOfIssues: ")


def test_unknown_route_returns_an_error_response(client):
    """Return the error response for an unknown API route."""
    response = client.get("/api/unknown")

    assert response.status_code == 404 and response.get_json()["error"]


# Origin of the Plugin Imports

@pytest.mark.parametrize("headers", [
    {"Origin": "https://untrusted.example"},
    {"Origin": "null"},
    {"Origin": "http://localhost:5001"},
    {"Origin": "https://localhost"},
    {"Sec-Fetch-Site": "cross-site"},
    {"Sec-Fetch-Site": "same-site"},
    {"Host": "untrusted.example"},
    {"Host": "localhost.untrusted.example"},
    {"Host": "192.168.1.5"},
    {"Origin": "http://user:password@localhost"},
    {"Origin": "http://localhost/page"},
])
def test_foreign_web_request_is_rejected_before_plugin_import(plugin, headers):
    """Reject a request of another origin without importing the plugin."""
    path, marker = plugin
    response = new_client().post("/api/agents/check", json={"path": path}, headers=headers)

    assert response.status_code == 403 and response.get_json()["error"]
    assert not marker.exists()
    assert "Access-Control-Allow-Origin" not in response.headers


@pytest.mark.parametrize("base_url, headers", [
    ("http://localhost", {}),
    ("http://localhost", {"Origin": "http://localhost"}),
    ("http://127.0.0.1:5001", {"Origin": "http://127.0.0.1:5001", "Sec-Fetch-Site": "same-origin"}),
    ("http://localhost:5001", {"Origin": "http://localhost:5001"}),
    ("http://[::1]:5001", {"Origin": "http://[::1]:5001"}),
    ("http://localhost:80", {"Origin": "http://localhost"}),
])
def test_local_operator_can_load_trusted_plugins(plugin, base_url, headers):
    """Load the plugin for a request of the same local origin."""
    path, marker = plugin
    response = new_client().post("/api/agents/check", base_url=base_url, json={"path": path},
                                          headers=headers)

    assert response.status_code == 200 and not response.get_json()["error"]
    assert response.get_json()["class_name"] == "LocalAgent"
    assert marker.read_text() == "imported"


def test_cross_origin_preflight_does_not_enable_plugin_requests():
    """Reject the preflight request of another origin."""
    response = new_client().options("/api/agents/check", headers={
        "Origin": "https://untrusted.example", "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "Content-Type"})

    assert response.status_code == 403
    assert "Access-Control-Allow-Origin" not in response.headers


# Tournament Configurations

def test_invalid_config_does_not_hide_valid_settings(workspace):
    """List the valid settings even when another configuration file is malformed."""
    Path("tournament_configurations/broken.yaml").write_text("- not a mapping")
    data = workspace.get("/api/configurations").get_json()

    assert not data["error"]
    assert len(data["settings"]) == len(data["invalidSettings"]) == 1
    assert data["settings"][0]["name"].replace("\\", "/").endswith("valid.yaml")
    assert data["settings"][0]["loggers"] == []


def test_invalid_config_is_not_saved(workspace):
    """Reject an invalid configuration without creating a settings file."""
    assert workspace.post("/api/configurations",
                          json={"config": {"name": "invalid", "agents": []}}).get_json()["error"]
    assert not Path("tournament_configurations/invalid.yaml").exists()


@pytest.mark.parametrize("name", [None, ""])
def test_config_without_name_is_not_saved(workspace, name):
    """Reject a valid configuration without a name, so no nameless settings file is created."""
    config = {"agents": ["BoulwareAgent", "ConcederAgent"], "domains": ["0"], "deadline_round": 8}
    if name is not None:
        config["name"] = name

    response = workspace.post("/api/configurations", json={"config": config})

    assert response.status_code == 400 and "name" in response.get_json()["errorMessage"]
    assert sorted(path.name for path in Path("tournament_configurations").iterdir()) == ["valid.yaml"]


def test_config_with_domain_bundle_is_saved_and_listed(workspace):
    """Save a configuration of the Web UI with a domain bundle instead of the domains, and list it with its bundle."""
    bundle = {"prefix": "Tour", "size_ranges": [[0, 32], [33, 64]], "repeat": 2, "settings": {"ApplyNoise": True}}
    config = {"name": "bundled", "agents": ["BoulwareAgent", "ConcederAgent"], "domains": [], "bundle": bundle,
              "deadline_round": 8}

    assert not workspace.post("/api/configurations", json={"config": config}).get_json()["error"]
    assert yaml.safe_load(Path("tournament_configurations/bundled.yaml").read_text())["bundle"] == bundle

    settings = {Path(setting["name"]).stem: setting
                for setting in workspace.get("/api/configurations").get_json()["settings"]}

    assert settings["bundled"]["bundle"] == bundle and settings["bundled"]["domains"] == []
    assert settings["valid"]["bundle"] is None

    # Exactly one of the domains and the bundle
    assert workspace.post("/api/configurations", json={"config": dict(config, domains=["0"])}).get_json()["error"]


def test_config_removal_stays_within_settings_directory(workspace):
    """Do not remove a file outside the settings directory."""
    target = Path("keep.yaml")
    target.write_text("keep")

    assert workspace.delete("/api/configurations", json={"name": str(target)}).get_json()["error"]
    assert target.read_text() == "keep"


def test_boolean_strings_of_the_editor_are_saved_as_booleans_and_legacy_files_run(workspace, monkeypatch):
    """Save the select values of the editor as YAML booleans, and run the files saved by the older editor."""
    config = {"name": "editor", "agents": ["BoulwareAgent"], "domains": ["0"], "deadline_round": 8,
              "shuffle": "false", "self_negotiation": "true", "learning": "true"}

    assert not workspace.post("/api/configurations", json={"config": config}).get_json()["error"]

    saved = yaml.safe_load(Path("tournament_configurations/editor.yaml").read_text())

    assert saved["shuffle"] is False and saved["self_negotiation"] is True and saved["learning"] is True

    jobs = delayed_threads(monkeypatch)
    legacy = Path("tournament_configurations/legacy.yaml")
    legacy.write_text(yaml.safe_dump({"agents": ["BoulwareAgent"], "domains": ["0"], "deadline_round": 8,
                                      "shuffle": "false", "self_negotiation": "true"}))

    assert not workspace.post("/api/tournaments", json={"path": str(legacy)}).get_json()["error"]
    assert len(jobs) == 1
    assert not workspace.get("/api/configurations").get_json()["invalidSettings"]


def test_settings_report_whether_the_tournament_can_continue_or_replay(workspace):
    """Report resumable (results) and replayable (session logs) settings."""
    def setting():
        return workspace.get("/api/configurations").get_json()["settings"][0]

    assert not setting()["resumable"] and not setting()["replayable"]

    Path("results/sessions").mkdir(parents=True)
    Path("results/sessions/Boulware_Conceder_Domain0.csv").write_text("")

    assert not setting()["resumable"] and setting()["replayable"]

    Path("results/results.csv").write_text("")

    assert setting()["resumable"] and "continue" not in setting() and "replay" not in setting()


# Tournaments

def test_newly_registered_tournament_can_be_polled_before_thread_starts(client, monkeypatch, tmp_path):
    """Report a pending tournament before its thread starts."""
    tournament = Tournament(TournamentConfig(agents=[BoulwareAgent, ConcederAgent],
                                             domains=["NoNoise_S_OppMed_BalZero_2"], deadline_round=8,
                                             result_dir=str(tmp_path / "run")))
    state(client).tournaments["pending.yaml"] = tournament
    data = client.get("/api/tournaments").get_json()
    pending = data["tournaments"][0]

    assert not data["error"]
    assert pending["status"] == "Pending"
    assert pending["start_time"] == pending["last_update"] == "TBD"
    assert pending["completed_percentage"] == "0.00 %"


def test_pending_tournament_reserves_slot_and_cancel_is_not_lost(workspace, monkeypatch):
    """Reserve the active slot, and keep the cancellation before the job starts."""
    jobs = delayed_threads(monkeypatch)
    request = {"path": VALID}

    def status():
        return workspace.get("/api/tournaments").get_json()["tournaments"][0]["status"]

    assert not workspace.post("/api/tournaments", json=request).get_json()["error"]
    assert workspace.post("/api/tournaments", json=request).get_json()["error"]
    assert workspace.delete("/api/domains", json={"domainNames": ["0"]}).get_json()["error"]

    tournament = state(workspace).tournaments[VALID]

    assert not workspace.delete("/api/tournaments", json=request).get_json()["error"]
    assert state(workspace).running and status() == "Cancelled"

    jobs[0]()

    assert tournament.killed and not state(workspace).running and status() == "Cancelled"
    assert not workspace.delete("/api/tournaments", json=request).get_json()["stopping"]
    assert not workspace.get("/api/tournaments").get_json()["tournaments"]
    assert not Path("results").exists()


def test_stopping_an_unknown_tournament_is_rejected(workspace):
    """Reject the stop request of a tournament which is not listed."""
    response = workspace.delete("/api/tournaments", json={"path": VALID})

    assert response.status_code == 400 and response.get_json()["errorMessage"] == "Unknown tournament."


def test_tournament_thread_which_cannot_start_releases_the_slot(workspace, monkeypatch):
    """Release the active slot and the listing when the background thread cannot start."""
    class FailingThread:
        def __init__(self, target, args, daemon):
            pass

        def start(self):
            raise RuntimeError("can't start new thread")

    monkeypatch.setattr(tournament_routes.threading, "Thread", FailingThread)

    assert workspace.post("/api/tournaments", json={"path": VALID}).get_json()["error"]
    assert not state(workspace).running and not state(workspace).tournaments

    delayed_threads(monkeypatch)

    assert not workspace.post("/api/tournaments", json={"path": VALID}).get_json()["error"]


def test_background_failure_is_visible_and_releases_slot(workspace, monkeypatch):
    """Report the failure of the background job, and release the active slot."""
    jobs = delayed_threads(monkeypatch)

    assert not workspace.post("/api/tournaments", json={"path": VALID}).get_json()["error"]

    jobs[0]()  # The workspace has no domain catalog
    response = workspace.get("/api/tournaments").get_json()
    record = response["tournaments"][0]

    assert not response["error"]
    assert record["status"] == "Error" and "catalog.xlsx" in record["errorMessage"]
    assert not state(workspace).running


@pytest.mark.parametrize("option, attribute", [("continue", "continue_tournament"), ("replay", "replay")])
@pytest.mark.parametrize("value, expected", [(None, False), (False, False), (True, True), ("true", True)])
def test_start_passes_continue_and_replay_options_to_the_tournament(workspace, monkeypatch, option, attribute, value,
                                                                     expected):
    """Start the tournament with the requested continue or replay option."""
    delayed_threads(monkeypatch)
    request = {"path": VALID} if value is None else {"path": VALID, option: value}

    assert not workspace.post("/api/tournaments", json=request).get_json()["error"]
    assert getattr(state(workspace).tournaments[VALID], attribute) is expected


@pytest.mark.parametrize("options", [{"continue": "yes"}, {"replay": 1}, {"continue": True, "replay": True}])
def test_start_rejects_invalid_continue_and_replay_options(workspace, options):
    """Reject non-boolean options and continuing together with replaying."""
    assert workspace.post("/api/tournaments", json={"path": VALID, **options}).get_json()["error"]
    assert not state(workspace).tournaments
