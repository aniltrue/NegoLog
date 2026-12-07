"""Tests of a logger: copy to tests/test_<logger>.py, replace the import and the constants, adapt the content checks.

The sessions run for real (small domain), and ``on_tournament_end`` is called on a **new** logger instance, as in a
parallel tournament where the session callbacks run in worker processes: a logger that keeps data in ``self`` between
the session callbacks and ``on_tournament_end`` fails here. The sessions are also replayed from their logs (as with
``replay: true``), where the agents do not run: a logger that reads the internal state of an agent fails here (delete
that test only if the logger is documented as not replay-safe). The content checks below are written for
``assets/dataset_logger_template.py`` (one row per offer in offer_dataset.parquet) - replace them with the outputs
of your logger, derived by hand from the sessions.
"""
import math
import os

import pandas as pd
import pytest

from agents import BoulwareAgent, ConcederAgent, HardHeaded
from nenv import SessionManager
from nenv.utils import LogTable

from my_loggers.my_logger import MyLogger  # TODO: your logger

DOMAIN = "NoNoise_S_OppMed_BalZero_2"
PAIRS = [(BoulwareAgent, ConcederAgent), (HardHeaded, ConcederAgent)]  #: One agreement-prone, one tough session
NAMESPACE = None              #: TODO: namespace of the columns your logger adds to the tournament log (None: none)
COLUMNS = set()               #: TODO: columns expected in that namespace (checked as a subset)
OUTPUT_FILE = "offer_dataset.parquet"   #: TODO: file written in on_tournament_end (None: none)


DEADLINE_ROUND = 30


def run_sessions(log_dir, deadline_round=DEADLINE_ROUND):
    """Run the sessions with one logger instance and return their tournament rows."""
    os.makedirs(os.path.join(log_dir, "sessions"), exist_ok=True)
    logger = MyLogger(log_dir)
    rows = []

    for agent_a, agent_b in PAIRS:
        manager = SessionManager(agent_a, agent_b, DOMAIN, None, deadline_round, [], [logger])
        path = os.path.join(log_dir, "sessions", f"{agent_a.__name__}_{agent_b.__name__}_Domain{DOMAIN}.csv")
        rows.append(manager.run(path))

    return rows


def tournament_logs(rows):
    """Tournament log of the sessions, as the tournament gives it to ``on_tournament_end``."""
    logs = LogTable(list(rows[0].keys()))

    for row in rows:
        logs.append(row)

    return logs


@pytest.fixture
def finished(tmp_path):
    """Sessions run, then ``on_tournament_end`` of a fresh logger instance (as in the main process)."""
    rows = run_sessions(str(tmp_path))
    names = sorted({row["TournamentResults"][key] for row in rows for key in ("AgentA", "AgentB")})
    MyLogger(str(tmp_path)).on_tournament_end(tournament_logs(rows), names, [DOMAIN], [])

    return tmp_path, rows


def test_sessions_end_without_error_and_with_the_columns(finished):
    """The callbacks do not break the sessions, and the tournament rows contain the logger's columns."""
    _, rows = finished

    for row in rows:
        assert row["TournamentResults"]["Result"] in ("Agreement", "Failure")

        if NAMESPACE is not None:
            assert COLUMNS <= set(row[NAMESPACE])
            assert all(not isinstance(value, float) or math.isfinite(value) for value in row[NAMESPACE].values())


def test_tournament_end_writes_the_output_from_the_saved_session_data(finished):
    """The output is written by a logger instance that did not see the sessions."""
    tmp_path, _ = finished

    if OUTPUT_FILE is not None:
        assert os.path.isfile(os.path.join(tmp_path, OUTPUT_FILE))


def test_replay_gives_the_same_columns_without_running_the_agents(finished):
    """The logger works when the sessions are replayed from their logs, and its numeric columns do not change."""
    tmp_path, rows = finished

    for (agent_a, agent_b), row in zip(PAIRS, rows):
        manager = SessionManager(agent_a, agent_b, DOMAIN, None, DEADLINE_ROUND, [], [MyLogger(str(tmp_path))])
        replayed = manager.run(row["TournamentResults"]["FilePath"], replay=True,
                               previous_result=row["TournamentResults"])

        assert replayed["TournamentResults"]["Result"] == row["TournamentResults"]["Result"]

        if NAMESPACE is not None:
            for column in COLUMNS:
                assert replayed[NAMESPACE][column] == pytest.approx(row[NAMESPACE][column], nan_ok=True)


def test_output_has_one_row_per_offer_of_each_session(finished):
    """Example content check (dataset template): the state is reset per session, so no offer is lost or repeated."""
    tmp_path, rows = finished
    data = pd.read_parquet(os.path.join(tmp_path, OUTPUT_FILE))

    for row in rows:
        result = row["TournamentResults"]
        session = data[(data["AgentA"] == result["AgentA"]) & (data["AgentB"] == result["AgentB"])]

        assert len(session) == result["NumOffer"]
        assert (session["Result"] == result["Result"]).all()
        assert session["UtilityA"].between(0., 1.).all() and session["UtilityB"].between(0., 1.).all()
