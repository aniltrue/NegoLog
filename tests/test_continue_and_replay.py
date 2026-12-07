"""Continue and replay tournaments from the existing results in a temporary result directory."""

import importlib
import shutil
from pathlib import Path
from typing import Any, Dict, List, Tuple, get_args

import pandas as pd
import pytest

from agents import BoulwareAgent, ConcederAgent
from nenv import Tournament
from nenv.logger import BidSpaceLogger, EstimatorMetricLogger, TournamentSummaryLogger
from nenv.utils.LogTable import LogFormat, LogTable, log_extension
from nenv.utils.TournamentConfig import TournamentConfig
from opponent_models import BayesianOpponentModel


# The tests compare only the logs, so the graphs are not drawn
pytestmark = [pytest.mark.filterwarnings("ignore:Result directory .* is not empty"),
              pytest.mark.usefixtures("no_graphs")]

# Format specific steps are checked in each log format, the other tests use only the default log format.
ONLY_PARQUET = pytest.mark.parametrize("log_format", ["Parquet"], indirect=True)


@pytest.fixture(scope="module", params=get_args(LogFormat))
def log_format(request) -> LogFormat:
    """Run each test for each log format."""
    return request.param


def tournament(result_dir: Path, log_format: LogFormat = "Parquet", **overrides: Any) -> Tournament:
    """Construct a small tournament with an opponent model and per-offer loggers."""
    arguments = {"agents": [BoulwareAgent, ConcederAgent], "domains": ["NoNoise_S_OppMed_BalZero_2"],
                 "loggers": [BidSpaceLogger, TournamentSummaryLogger, EstimatorMetricLogger],
                 "estimators": [BayesianOpponentModel], "deadline_time": None, "deadline_round": 10,
                 "repeat": 2, "seed": 1, "result_dir": str(result_dir), "log_format": log_format}
    arguments.update(overrides)
    return Tournament(TournamentConfig(**arguments))


def results_path(result_dir: Path, log_format: LogFormat) -> Path:
    """Path of the tournament log in the log format."""
    return Path(result_dir) / ("results" + log_extension(log_format))


def session_path(result_dir: Path, name: str, log_format: LogFormat) -> Path:
    """Path of the session log in the log format."""
    return Path(result_dir) / "sessions" / (name + log_extension(log_format))


def results(result_dir: Path, log_format: LogFormat) -> pd.DataFrame:
    """Read the tournament results."""
    return LogTable.load(str(results_path(result_dir, log_format)), log_format,
                         dtype={"TournamentResults": {"DomainName": str}}).to_data_frame("TournamentResults")


def save_results(frame: pd.DataFrame, result_dir: Path, log_format: LogFormat):
    """Overwrite the tournament results with the given rows."""
    log = LogTable(["TournamentResults"])

    for row in frame.to_dict("records"):
        log.append({"TournamentResults": row})

    log.save(str(results_path(result_dir, log_format)), log_format)


def record_sessions(monkeypatch) -> List[str]:
    """Record the session log file name of each session started by the tournament."""
    module = importlib.import_module("nenv.Tournament")
    original_run = module.SessionManager.run
    started = []

    def run(self, save_path, *args):
        """Record the session before running it."""
        started.append(Path(save_path).name)
        return original_run(self, save_path, *args)

    monkeypatch.setattr(module.SessionManager, "run", run)
    return started


@pytest.fixture(scope="module")
def played_once(tmp_path_factory, log_format, no_graphs) -> Path:
    """Play the tournament once into a temporary directory for all tests."""
    path = tmp_path_factory.mktemp("played") / "results"
    tournament(path, log_format).run()
    return path


@pytest.fixture
def played(played_once, tmp_path) -> Path:
    """Provide a separate temporary copy of the played tournament for each test."""
    return Path(shutil.copytree(played_once, tmp_path / "results"))


def log_files(directory: Path, log_format: LogFormat) -> Dict[Tuple[str, str], pd.DataFrame]:
    """Read each namespace of every session log and the results without the real-time columns."""
    extension = log_extension(log_format)
    frames = {}
    for path in sorted((directory / "sessions").glob("*" + extension)) + [results_path(directory, log_format)]:
        log = LogTable.load(str(path), log_format)
        for namespace in log.namespaces:
            frame = log.to_data_frame(namespace)
            frames[(path.name, namespace)] = frame.drop(columns=[column for column in
                                                                 ["ElapsedTime", "SessionRealTime", "FilePath"]
                                                                 if column in frame])
    return frames


@ONLY_PARQUET
def test_results_are_saved_after_each_session(tmp_path, monkeypatch, log_format):
    """Save the results after each completed session."""
    module = importlib.import_module("nenv.Tournament")
    original_run = module.SessionManager.run
    saved_rows = []

    def count_saved_rows(self, save_path, *args):
        """Record the number of saved rows before each session starts."""
        saved_rows.append(len(results(tmp_path / "results", log_format)))
        return original_run(self, save_path, *args)

    monkeypatch.setattr(module.SessionManager, "run", count_saved_rows)
    tournament(tmp_path / "results", log_format).run()
    assert saved_rows == [0, 1, 2, 3]


def test_continue_runs_only_the_missing_negotiations(played, monkeypatch, log_format):
    """Continue the tournament from the results without cleaning the result directory."""
    previous = results(played, log_format)
    save_results(previous.iloc[:1], played, log_format)
    marker = played / "previous.txt"
    marker.write_text("preserve")
    started = record_sessions(monkeypatch)
    tournament(played, log_format, continue_tournament=True).run()
    current = results(played, log_format)
    assert len(started) == 3 and marker.read_text() == "preserve"
    assert Path(previous.loc[0, "FilePath"]).name not in started
    assert current[["AgentA", "AgentB"]].value_counts().to_dict() == {("Boulware", "Conceder"): 2,
                                                                      ("Conceder", "Boulware"): 2}
    assert current["FilePath"].map(lambda path: Path(path).name).is_unique
    assert set(current["DomainName"]) == {"NoNoise_S_OppMed_BalZero_2"}


@ONLY_PARQUET
def test_continue_without_results_starts_a_new_tournament(tmp_path, log_format):
    """Start from scratch when there are no results to continue."""
    tournament(tmp_path / "results", log_format, continue_tournament=True).run()
    assert len(results(tmp_path / "results", log_format)) == 4


def test_replay_regenerates_the_same_session_logs_and_results(played_once, played, monkeypatch, log_format):
    """Reproduce the opponent model and logger outputs without running the agents."""
    for agent_class in [BoulwareAgent, ConcederAgent]:
        monkeypatch.setattr(agent_class, "act", lambda self, t: pytest.fail("Agents must not act in the replay."))
    tournament(played, log_format, replay=True).run()
    original, replayed = log_files(played_once, log_format), log_files(played, log_format)
    assert original.keys() == replayed.keys()
    for key in original:
        pd.testing.assert_frame_equal(original[key], replayed[key], check_exact=False, rtol=1e-9)


@ONLY_PARQUET
def test_replay_runs_a_missing_session_normally_with_warning(played, monkeypatch, log_format):
    """Warn and run the session normally when its log is missing."""
    missing = session_path(played, "Conceder_Boulware_DomainNoNoise_S_OppMed_BalZero_2", log_format)
    missing.unlink()
    started = record_sessions(monkeypatch)
    with pytest.warns(UserWarning, match=missing.name):
        tournament(played, log_format, replay=True).run()
    assert missing.exists()
    assert len(started) == 4 and len(results(played, log_format)) == 4


@ONLY_PARQUET
def test_replay_keeps_outcomes_that_are_not_in_the_session_log(played, log_format):
    """Take Error and TimedOut outcomes from the previous results."""
    previous = results(played, log_format)
    previous.loc[0, ["Result", "Who", "Round", "Time"]] = ["Error", "A", 0, 0.]
    save_results(previous, played, log_format)
    LogTable(["Session"]).save(str(played / "sessions" / Path(previous.loc[0, "FilePath"]).name), log_format)
    tournament(played, log_format, replay=True).run()
    row = results(played, log_format).iloc[0]
    assert row["Result"] == "Error" and row["Who"] == "A"
    assert row["AgentAUtility"] == 0.


@ONLY_PARQUET
def test_replay_without_results_rebuilds_them_from_the_session_logs(played, log_format):
    """Rebuild the results only from the session logs."""
    expected = results(played, log_format)
    results_path(played, log_format).unlink()
    tournament(played, log_format, replay=True).run()
    columns = ["AgentA", "AgentB", "Result", "Round", "AgentAUtility", "AgentBUtility"]
    pd.testing.assert_frame_equal(expected[columns], results(played, log_format)[columns])
