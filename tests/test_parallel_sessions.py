"""Run the sessions in parallel worker processes and recover the sessions of the killed worker processes."""

import multiprocessing
import os
import time
from pathlib import Path
from typing import Any, Dict, Tuple

import pandas as pd
import pytest

from agents import BoulwareAgent, ConcederAgent, PonPokoAgent
from nenv import Session, Tournament
from nenv.logger import AbstractLogger, BidSpaceLogger, EstimatorMetricLogger, MoveAnalyzeLogger, \
    TournamentSummaryLogger, UtilityDistributionLogger
from nenv.utils.LogTable import LogTable
from nenv.utils.ProcessManager import WorkerPool
from nenv.utils.TournamentConfig import TournamentConfig
from opponent_models import ClassicFrequencyOpponentModel


class CrashingAgent(BoulwareAgent):
    """Terminate its process after receiving three offers."""

    @property
    def name(self) -> str:
        return "Crashing"

    def act(self, t: float):
        if len(self.last_received_bids) >= 3:
            os._exit(1)

        return super().act(t)


class StuckAgent(BoulwareAgent):
    """Wait in a native code, which cannot be killed by the thread, after receiving three offers."""

    @property
    def name(self) -> str:
        return "Stuck"

    def initiate(self, opponent_name):
        Session.TIME_OUT_TOLERANCE = .2  # Only in its own worker process, so that the test does not wait 5 seconds

        super().initiate(opponent_name)

    def act(self, t: float):
        if len(self.last_received_bids) >= 3:
            time.sleep(3600)

        return super().act(t)


class OfferCountLogger(AbstractLogger):
    """Carry the number of offers of each session to the end of the tournament via the session data."""

    def on_session_end(self, final_row, session):
        self.offers = session.get_number_of_offers()  # Not available in the main process

        self.save_session_data(session, {"NumOffer": session.get_number_of_offers()})

        return {}

    def on_tournament_end(self, tournament_logs, agent_names, domain_names, estimator_names):
        rows = tournament_logs.to_data_frame("TournamentResults").to_dict("records")

        pd.DataFrame([{"Saved": self.load_session_data(row)["NumOffer"], "Logged": row["NumOffer"]}
                      for row in rows]).to_csv(self.get_path("offer_counts.csv"), index=False)


def divider_factory(numerator: float):
    """Create the process of a worker, which divides the numerator by the given job."""
    return lambda denominator: numerator / denominator


def tournament(result_dir: Path, **overrides: Any) -> Tournament:
    """Construct a small seeded tournament with a random agent, an opponent model and per-offer loggers."""
    arguments = {"agents": [BoulwareAgent, ConcederAgent, PonPokoAgent], "domains": ["NoNoise_S_OppMed_BalZero_2"],
                 "loggers": [BidSpaceLogger, MoveAnalyzeLogger, UtilityDistributionLogger, TournamentSummaryLogger,
                             EstimatorMetricLogger],
                 "estimators": [ClassicFrequencyOpponentModel], "deadline_round": 10, "seed": 7,
                 "result_dir": str(result_dir)}
    arguments.update(overrides)

    return Tournament(TournamentConfig(**arguments))


def results(result_dir: Path) -> pd.DataFrame:
    """Read the tournament results ordered by the session log file names."""
    frame = LogTable.load(str(Path(result_dir) / "results.csv"), "CSV").to_data_frame("TournamentResults")
    frame["FilePath"] = frame["FilePath"].map(lambda path: Path(path).name)

    return frame.sort_values("FilePath").reset_index(drop=True)


def log_files(result_dir: Path) -> Dict[Tuple[str, str], pd.DataFrame]:
    """Read each namespace of every session log and the results without the real-time columns."""
    frames = {}

    for path in sorted((Path(result_dir) / "sessions").glob("*.csv")) + [Path(result_dir) / "results.csv"]:
        log = LogTable.load(str(path), "CSV")

        for namespace in log.namespaces:
            frame = log.to_data_frame(namespace)

            if path.name == "results.csv":  # The order of the tournament rows is the completion order
                order = log.to_data_frame("TournamentResults")["FilePath"].map(lambda value: Path(value).name)
                frame = frame.iloc[order.argsort()].reset_index(drop=True)

            frames[(path.name, namespace)] = frame.drop(columns=[column for column in
                                                                 ["ElapsedTime", "SessionRealTime", "FilePath"]
                                                                 if column in frame])

    return frames


def test_parallel_sessions_generate_the_same_logs_as_sequential_sessions(tmp_path, monkeypatch, capsys, no_graphs):
    """Generate the same session logs and tournament rows with and without the worker processes."""
    monkeypatch.setattr(os, "cpu_count", lambda: 4)

    tournament(tmp_path / "sequential", repeat=2).run()

    assert "Number of Worker" not in capsys.readouterr().out

    tournament(tmp_path / "parallel", repeat=2, n_worker=-1).run()

    assert "Number of Worker = 4 / 4" in capsys.readouterr().out.splitlines()  # All threads

    sequential, parallel = log_files(tmp_path / "sequential"), log_files(tmp_path / "parallel")

    assert len(results(tmp_path / "parallel")) == 12
    assert sequential.keys() == parallel.keys()

    for key in sequential:
        pd.testing.assert_frame_equal(sequential[key], parallel[key])

    assert (tmp_path / "parallel" / "summary.xlsx").is_file()
    assert not (tmp_path / "parallel" / "temp").exists()  # Journals are removed
    assert multiprocessing.active_children() == []


def test_seeded_sessions_do_not_depend_on_the_session_order(tmp_path, no_graphs):
    """Generate the same logs when the sessions are shuffled."""
    tournament(tmp_path / "ordered").run()
    tournament(tmp_path / "shuffled", shuffle=True).run()

    ordered, shuffled = log_files(tmp_path / "ordered"), log_files(tmp_path / "shuffled")

    for key in ordered:
        pd.testing.assert_frame_equal(ordered[key], shuffled[key])


def test_session_of_terminated_worker_is_replayed_for_the_loggers(tmp_path, no_graphs):
    """Log the session as an error of the running agent, and call the loggers for its offers."""
    with pytest.warns(UserWarning, match="Worker process is killed"):
        tournament(tmp_path / "results", agents=[CrashingAgent, ConcederAgent], n_worker=2).run()

    rows = results(tmp_path / "results")
    crashed = rows[rows["AgentA"] == "Crashing"].iloc[0]

    assert len(rows) == 2
    assert crashed["Result"] == "Error" and crashed["Who"] == "A" and crashed["AgentAUtility"] == 0.
    assert crashed["NumOffer"] == 6 and crashed["Round"] == 3

    session_log = LogTable.load(str(tmp_path / "results" / "sessions" / crashed["FilePath"]), "CSV")

    assert len(session_log) == 6
    assert session_log.to_data_frame("Session")["NashDistance"].notna().all()  # BidSpaceLogger
    assert session_log.to_data_frame("Classic Frequency Opponent Model")["RMSE"].notna().all()  # EstimatorMetricLogger
    assert (tmp_path / "results" / "summary.xlsx").is_file()


def test_stuck_agent_is_killed_by_the_watchdog(tmp_path):
    """Kill the worker process whose agent cannot be killed, and log the session as timed out."""
    start_time = time.time()

    with pytest.warns(UserWarning, match="Worker process is killed"):
        tournament(tmp_path / "results", agents=[ConcederAgent, StuckAgent], loggers=[BidSpaceLogger], estimators=[],
                   deadline_time=1, n_worker=2).run()

    rows = results(tmp_path / "results")
    stuck = rows[rows["AgentA"] == "Stuck"].iloc[0]

    assert time.time() - start_time < 30
    assert len(rows) == 2
    assert stuck["Result"] == "TimedOut" and stuck["Who"] == "A" and stuck["AgentAUtility"] == 0.
    assert stuck["NumOffer"] == 6
    assert pd.notna(stuck["NashDistance"])  # The loggers are called
    assert multiprocessing.active_children() == []


def test_killed_tournament_stops_the_worker_processes(tmp_path):
    """Stop the running sessions immediately and keep the completed ones."""
    instance = tournament(tmp_path / "results", repeat=3, n_worker=2)
    update = instance.tournament_process.update

    def kill(session, elapsed_time):
        """Kill the tournament when the first session is completed."""
        instance.killed = True

        return update(session, elapsed_time)

    instance.tournament_process.update = kill
    instance.run()

    assert 1 <= len(results(tmp_path / "results")) < 18
    assert not (tmp_path / "results" / "summary.xlsx").exists()
    assert multiprocessing.active_children() == []


def test_session_data_is_available_at_the_end_of_parallel_tournament(tmp_path, capsys):
    """Load the data saved in the worker processes at the end of the tournament."""
    instance = tournament(tmp_path / "results", loggers=[OfferCountLogger], n_worker=2)
    instance.run()

    assert f"Number of Worker = 2 / {os.cpu_count()}" in capsys.readouterr().out.splitlines()

    counts = pd.read_csv(tmp_path / "results" / "offer_counts.csv")

    assert len(counts) == 6 and (counts["Saved"] == counts["Logged"]).all()
    assert not hasattr(instance.loggers[0], "offers")  # The session callbacks run in the worker processes
    assert len(list((tmp_path / "results" / "logger_data" / "OfferCountLogger").glob("*.pkl"))) == 6


def test_exception_of_a_job_is_raised_by_the_pool_and_stops_the_workers(tmp_path):
    """Raise the exception of a job with its traceback in the main process, and kill the worker processes."""
    pool = WorkerPool(2, divider_factory, (6.,), str(tmp_path / "journals"))
    completed = []

    with pytest.raises(RuntimeError, match="ZeroDivisionError"):
        for job, result, failure in pool.run([(2.,), (0.,)], lambda: False):
            completed.append((job, result, failure))

    assert completed in ([], [((2.,), 3., None)])
    assert multiprocessing.active_children() == []
