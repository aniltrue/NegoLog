"""Tournaments: the schedule, the loggers, the result directory and the saved results."""
import importlib
import inspect
import os
import warnings
from pathlib import Path

import pandas as pd
import pytest

from agents import BoulwareAgent, ConcederAgent
import nenv.logger
from nenv import Tournament
from nenv.logger import (AbstractLogger, BidSpaceLogger, EstimatedMoveLogger, EstimatorMetricLogger,
                         EstimatorOnlyFinalMetricLogger, EstimatorStatisticalTestLogger, MoveAnalyzeLogger,
                         TournamentSummaryLogger)
from nenv.utils import OSUtils
from nenv.utils.LogTable import LogTable
from nenv.utils.TournamentConfig import TournamentConfig
from opponent_models import BayesianOpponentModel


def tournament(tmp_path, **overrides) -> Tournament:
    """Construct a minimal tournament with an isolated result directory."""
    arguments = {"agents": [BoulwareAgent, ConcederAgent], "domains": ["NoNoise_S_OppMed_BalZero_2"],
                 "deadline_round": 1, "result_dir": str(tmp_path / "results"), **overrides}

    return Tournament(TournamentConfig(**arguments))


def results(tmp_path) -> pd.DataFrame:
    """Read the tournament results."""
    return LogTable.load(str(tmp_path / "results/results.csv"), "CSV").to_data_frame("TournamentResults")


def previous_results(tmp_path) -> Path:
    """Create a result directory containing a file of a previous tournament."""
    output = tmp_path / "results"
    output.mkdir()
    marker = output / "previous.txt"
    marker.write_text("previous")

    return marker


# Schedule

def test_class_order_is_kept_without_duplicates(tmp_path):
    """Keep the given order of the agents and remove the duplicates."""
    assert tournament(tmp_path, agents=[ConcederAgent, BoulwareAgent, ConcederAgent]).agent_classes == \
           [ConcederAgent, BoulwareAgent]

    with pytest.raises(ValueError, match="two different agents"):
        tournament(tmp_path, agents=[BoulwareAgent, BoulwareAgent])

    assert tournament(tmp_path, agents=[BoulwareAgent], self_negotiation=True).generate_combinations()


def test_repeat_suffix_separates_the_session_logs(tmp_path):
    """Add the repeat suffix to the session log file names of the repetitions."""
    combinations = tournament(tmp_path, repeat=3).generate_combinations()

    assert [suffix for *_, suffix in combinations] == ["", "_repeat2", "_repeat3"] * 2


def test_repeated_sessions_keep_separate_logs_and_estimator_observations(tmp_path):
    """Each repetition has its own session log, and the estimator metrics of each offer are read once."""
    class ReadMetrics(EstimatorMetricLogger):
        def on_tournament_end(self, logs, agent_names, domains, estimator_names):
            self.series = self.get_estimator_results(logs, estimator_names)[0]

    instance = tournament(tmp_path, loggers=[ReadMetrics], estimators=[BayesianOpponentModel], deadline_round=8,
                          repeat=2, seed=42)
    instance.run()
    rows = results(tmp_path)

    assert len(rows) == rows["FilePath"].nunique() == 4
    assert len(list((tmp_path / "results/sessions").glob("*.csv"))) == 4
    assert sum("_repeat2" in path for path in rows["FilePath"]) == 2

    offers = sum(int((LogTable.load(path, "CSV").to_data_frame("Session")["Action"] == "Offer").sum())
                 for path in rows["FilePath"])
    series = next(iter(instance.loggers[0].series.values()))

    assert sum(len(round_values) for round_values in series) == 2 * offers


# Loggers

def test_loggers_are_sorted_after_their_dependencies(tmp_path):
    """Call the dependencies first, and keep the configured order otherwise."""
    loggers = tournament(tmp_path, loggers=[TournamentSummaryLogger, EstimatedMoveLogger, BidSpaceLogger,
                                            MoveAnalyzeLogger]).loggers

    assert [logger.__class__ for logger in loggers] == [BidSpaceLogger, MoveAnalyzeLogger, TournamentSummaryLogger,
                                                         EstimatedMoveLogger]


def test_subclass_of_dependency_satisfies_it(tmp_path):
    """Accept a subclass of a dependency, and call every matching logger first."""
    class CustomBidSpaceLogger(BidSpaceLogger):
        pass

    loggers = tournament(tmp_path, loggers=[TournamentSummaryLogger, CustomBidSpaceLogger]).loggers

    assert [logger.__class__ for logger in loggers] == [CustomBidSpaceLogger, TournamentSummaryLogger]

    loggers = tournament(tmp_path, loggers=[TournamentSummaryLogger, CustomBidSpaceLogger, BidSpaceLogger]).loggers

    assert loggers[-1].__class__ is TournamentSummaryLogger


@pytest.mark.parametrize("metric_logger", [EstimatorOnlyFinalMetricLogger, EstimatorMetricLogger])
def test_either_estimator_metric_logger_satisfies_the_estimator_tests(tmp_path, metric_logger):
    """The statistical tests of the opponent models need the final metrics of either estimator metric logger."""
    loggers = tournament(tmp_path, loggers=[EstimatorStatisticalTestLogger, metric_logger]).loggers

    assert [logger.__class__ for logger in loggers] == [metric_logger, EstimatorStatisticalTestLogger]


def test_missing_and_circular_logger_dependencies_are_rejected(tmp_path):
    """Report the missing and circular dependencies before the tournament starts."""
    with pytest.raises(ValueError, match=r"Missing dependencies in loggers: \['BidSpaceLogger'\]"):
        tournament(tmp_path, loggers=[TournamentSummaryLogger])

    class FirstLogger(AbstractLogger):
        @staticmethod
        def dependencies():
            return frozenset({SecondLogger})

    class SecondLogger(AbstractLogger):
        @staticmethod
        def dependencies():
            return frozenset({FirstLogger})

    with pytest.raises(ValueError, match="Circular dependencies"):
        tournament(tmp_path, loggers=[FirstLogger, SecondLogger])

    class NamedLogger(AbstractLogger):
        @staticmethod
        def dependencies():
            return frozenset({"BidSpaceLogger"})

    with pytest.raises(TypeError, match="must be AbstractLogger subclasses"):
        tournament(tmp_path, loggers=[NamedLogger])


LOGGERS = [logger for _, logger in inspect.getmembers(nenv.logger, inspect.isclass)
           if issubclass(logger, AbstractLogger) and logger is not AbstractLogger]


@pytest.mark.parametrize("deadline_round", [1, 30], ids=["no_agreement", "agreement"])
def test_every_built_in_logger_completes_a_tournament(tmp_path, deadline_round):
    """All built-in loggers work together, also when no agent reaches an agreement (undefined acceptance times)."""
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)

        tournament(tmp_path, loggers=LOGGERS, estimators=[BayesianOpponentModel], deadline_round=deadline_round,
                   seed=1).run()

    rows = results(tmp_path)
    summary = pd.read_excel(tmp_path / "results/summary.xlsx", sheet_name=None)

    assert len(rows) == 2 and (rows["Result"] == "Agreement").any() == (deadline_round > 1)
    assert all(not frame.empty for frame in summary.values())
    assert (tmp_path / "results/opponent model/estimator_summary.xlsx").is_file()


def test_initialization_errors_finish_without_fake_curves(tmp_path):
    """A tournament where every session fails in the initiation ends without drawing the estimator curves."""
    class Broken(BoulwareAgent):
        def initiate(self, opponent_name):
            raise ValueError("initialization failed")

    instance = tournament(tmp_path, agents=[Broken, ConcederAgent], loggers=[EstimatorMetricLogger],
                          estimators=[BayesianOpponentModel], deadline_round=2)
    instance.run()

    assert results(tmp_path)["Result"].tolist() == ["Error", "Error"]
    assert not instance.tournament_process.is_active
    assert not [path for path in (tmp_path / "results").rglob("*") if path.suffix in (".png", ".svg", ".html")]


# Result Directory

def test_result_directory_is_cleaned_with_a_warning(tmp_path):
    """Delete the existing result directory by default with a warning."""
    marker = previous_results(tmp_path)

    with pytest.warns(UserWarning, match="existing files are deleted"):
        tournament(tmp_path).run()

    assert not marker.exists()
    assert (tmp_path / "results/results.csv").is_file()


@pytest.mark.parametrize("answer, started", [("y", True), ("Yes", True), ("n", False), ("", False)])
def test_user_is_asked_before_overwriting_the_result_directory(tmp_path, monkeypatch, answer, started):
    """Ask the user in the console before overwriting a nonempty result directory without cleaning."""
    monkeypatch.setattr("builtins.input", lambda prompt: answer)
    marker = previous_results(tmp_path)

    tournament(tmp_path, clean_result_dir=False).run()

    assert marker.exists()
    assert (tmp_path / "results/results.csv").is_file() is started


def test_killed_tournament_does_not_start_or_replace_results(tmp_path, monkeypatch):
    """Do not start the tournament, and keep the existing results if it is killed before it starts."""
    instance = tournament(tmp_path)
    marker = previous_results(tmp_path)
    instance.killed = True
    monkeypatch.setattr(instance, "_prepare_output", lambda: pytest.fail("Killed tournament must not start."))

    instance.run()

    assert marker.read_text() == "previous"


def test_cancellation_before_first_session_does_not_construct_agents(tmp_path, monkeypatch):
    """Skip the agent construction when the cancellation precedes the first session."""
    instance = tournament(tmp_path)
    generate_combinations = instance.generate_combinations

    def cancel_after_combinations():
        instance.killed = True
        return generate_combinations()

    monkeypatch.setattr(instance, "generate_combinations", cancel_after_combinations)
    monkeypatch.setattr(importlib.import_module("nenv.Tournament"), "SessionManager",
                        lambda *args, **kwargs: pytest.fail("Cancelled session started."))

    instance.run()

    assert instance.tournament_process.completed_number_of_sessions == 0


def test_domain_metadata_is_selected_by_name_and_preserves_leading_zero(tmp_path, monkeypatch):
    """Select the catalog rows by the exact domain names including the leading zeros."""
    module = importlib.import_module("nenv.Tournament")
    instance = tournament(tmp_path)
    instance.domains = ["01", "paper-domain"]
    (tmp_path / "results").mkdir()
    catalog = pd.DataFrame({"DomainName": ["other", "paper-domain", "01"], "Size": [9, 3, 2],
                            "Unnamed: 0": [3, 1, 2]}, index=[99, 80, 70])
    monkeypatch.setattr(module.pd, "read_excel", lambda *args, **kwargs: catalog)

    instance.extract_domains()

    monkeypatch.undo()
    result = pd.read_excel(tmp_path / "results/domains.xlsx", dtype={"DomainName": str})

    assert set(result["DomainName"]) == {"01", "paper-domain"}
    assert set(result["Size"]) == {2, 3}
    assert not any(name.startswith("Unnamed") for name in result.columns)


def test_tournament_succeeds_when_the_result_folder_cannot_be_opened(tmp_path, monkeypatch, capsys):
    """Headless Linux (servers, containers, WSL) has no xdg-open; the results must still count as a success."""
    def no_file_manager(path):
        raise OSError("'xdg-open' is not available")

    monkeypatch.setattr(importlib.import_module("nenv.Tournament"), "open_folder", no_file_manager)

    tournament(tmp_path, deadline_round=5, seed=1).run()

    assert (tmp_path / "results/results.csv").exists()
    assert "Results are saved in" in capsys.readouterr().out


def test_open_folder_reports_a_missing_linux_file_manager(tmp_path, monkeypatch):
    """Raise an error instead of calling a missing file manager."""
    calls = []
    monkeypatch.setattr(OSUtils.platform, "system", lambda: "Linux")
    monkeypatch.setattr(OSUtils.shutil, "which", lambda name: None)
    monkeypatch.setattr(OSUtils.subprocess, "call", calls.append)

    with pytest.raises(OSError, match="xdg-open"):
        OSUtils.open_folder(str(tmp_path))

    assert calls == []


@pytest.mark.parametrize("system", ["Windows", "Darwin", "Linux", "Unknown"])
def test_open_folder_uses_the_file_manager_of_the_platform(tmp_path, monkeypatch, system):
    """Open the absolute path via the file manager of the operating system, and reject an unknown system."""
    calls = []
    monkeypatch.setattr(OSUtils.platform, "system", lambda: system)
    monkeypatch.setattr(OSUtils.shutil, "which", lambda name: name)
    monkeypatch.setattr(OSUtils.subprocess, "call", calls.append)
    monkeypatch.setattr(OSUtils.os, "startfile", calls.append, raising=False)

    if system == "Unknown":
        with pytest.raises(OSError, match="Unsupported"):
            OSUtils.open_folder(str(tmp_path))

        assert calls == []
    else:
        OSUtils.open_folder(str(tmp_path))

        path = os.path.realpath(tmp_path)

        assert calls == [{"Windows": path, "Darwin": ["open", path], "Linux": ["xdg-open", path]}[system]]


# Learning

class LearningAgent(BoulwareAgent):
    """Record the opponent names and the storage directories, and count the sessions in the storage."""
    calls = []

    @property
    def name(self) -> str:
        return "LearningAgent"

    def initiate(self, opponent_name):
        super().initiate(opponent_name)
        LearningAgent.calls.append(("initiate", opponent_name, self.storage_dir))

    def terminate(self, is_accepted, opponent_name, t):
        LearningAgent.calls.append(("terminate", opponent_name, self.storage_dir))

        if self.storage_dir is not None:
            with open(os.path.join(self.storage_dir, "history.txt"), "a") as file:
                file.write(opponent_name + "\n")


@pytest.fixture
def storage(tmp_path, monkeypatch) -> Path:
    """Isolate the agent storage, and reset the recorded calls."""
    monkeypatch.setattr(Tournament, "AGENT_STORAGE_DIR", str(tmp_path / "agent_storage"))
    LearningAgent.calls = []

    return tmp_path / "agent_storage"


def test_agents_get_no_opponent_name_and_storage_without_learning(tmp_path, storage):
    """Give None as the opponent name and the storage directory, and create no storage by default."""
    tournament(tmp_path, agents=[LearningAgent, ConcederAgent], deadline_round=3).run()

    assert len(LearningAgent.calls) == 4
    assert all(opponent_name is None and storage_dir is None for _, opponent_name, storage_dir in LearningAgent.calls)
    assert not storage.exists()


def test_agents_get_opponent_name_and_their_own_storage_with_learning(tmp_path, storage):
    """Give the opponent name and the storage of the agent, which is kept between the sessions."""
    tournament(tmp_path, agents=[LearningAgent, ConcederAgent], deadline_round=3, repeat=2, learning=True).run()

    agent_storage = storage / "results" / "LearningAgent"

    assert len(LearningAgent.calls) == 8
    assert {(opponent_name, storage_dir) for _, opponent_name, storage_dir in LearningAgent.calls} == \
           {("Conceder", str(agent_storage))}
    assert (agent_storage / "history.txt").read_text().split() == ["Conceder"] * 4
    assert (storage / "results" / "Conceder").is_dir()


def test_self_negotiation_shares_the_storage_of_the_agent(tmp_path, storage):
    """Both sides of a self-negotiation use the same storage and get the name of the agent as the opponent name."""
    tournament(tmp_path, agents=[LearningAgent], self_negotiation=True, deadline_round=3, learning=True).run()

    assert (storage / "results" / "LearningAgent" / "history.txt").read_text().split() == ["LearningAgent"] * 2


@pytest.mark.parametrize("mode", ["new", "continue", "replay"])
def test_storage_is_deleted_only_when_a_new_tournament_starts(tmp_path, storage, mode):
    """Delete the storage of the tournament for a new tournament, and keep it for continue and replay."""
    tournament(tmp_path, agents=[LearningAgent, ConcederAgent], deadline_round=3, learning=True).run()

    marker = storage / "results" / "LearningAgent" / "marker.txt"
    marker.write_text("learned")
    other = storage / "other_tournament" / "LearningAgent"
    other.mkdir(parents=True)

    overrides = {"continue": True} if mode == "continue" else {"replay": True} if mode == "replay" else {}

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)

        tournament(tmp_path, agents=[LearningAgent, ConcederAgent], deadline_round=3, learning=True,
                   **overrides).run()

    assert marker.exists() == (mode != "new")
    assert other.is_dir()  # Other tournaments are not affected
