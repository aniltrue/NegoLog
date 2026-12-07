"""Sessions: the process manager, the errors of the agents, the time-based deadline and the replay of the logs."""
import copy
import json
import math
import sys
import threading
import time
from types import SimpleNamespace

import pytest

from agents import BoulwareAgent, ConcederAgent
from nenv import Bid, EditablePreference, Session, SessionManager
from nenv.Action import Accept
from nenv.SessionReplay import SessionReplay
from nenv.logger import AbstractLogger
from nenv.utils.KillableThread import KillableThread
from nenv.utils.LogTable import LogTable
from nenv.utils.ProcessManager import ProcessManager


class LateAgent(BoulwareAgent):
    """Spend half of the deadline in the first offer, then never return."""

    def act(self, t: float):
        if len(self.last_received_bids) == 0:
            time.sleep(1.)

            return super().act(t)

        while True:
            pass


class SlowLogger(AbstractLogger):
    """Spend time for each offer."""

    def on_offer(self, agent, offer, time_, session):
        time.sleep(.05)

        return {}


class RecordingLogger(AbstractLogger):
    """Record the result received by the session end callback."""

    def on_session_end(self, final_row, session):
        return {"Recorded": {"Result": final_row["TournamentResults"]["Result"]}}


def run(tmp_path, agent_a=BoulwareAgent, agent_b=ConcederAgent, deadline_time=None, deadline_round=20, loggers=(),
        replay=False):
    """Run a session in the domain "NoNoise_S_OppMed_BalZero_2", and return the session manager and the result."""
    manager = SessionManager(agent_a, agent_b, "NoNoise_S_OppMed_BalZero_2", deadline_time, deadline_round, [],
                             list(loggers))

    return manager, manager.run(str(tmp_path / "session.csv"), replay=replay)


# Process Manager

@pytest.mark.parametrize("arguments", [None, [], {}, [1], {"value": 1}])
def test_process_errors_are_recorded_and_do_not_leak_to_next_call(arguments):
    """Record the exception of the process, and reset it on the next call."""
    manager = ProcessManager()
    error = ValueError("callback failed")

    def fail(*args, **kwargs):
        raise error

    assert manager.run(fail, 2., arguments) is None
    assert manager.has_exception and manager.exception is error and not manager.time_outed
    assert manager.run(lambda: 42, 2.) == 42
    assert not manager.has_exception and manager.exception is None


def test_python_callback_timeout_kills_the_thread():
    """A process exceeding the timeout is killed as timed out."""
    def busy():
        while True:
            pass

    manager = ProcessManager()
    manager.run(busy, .02)

    assert manager.time_outed and not manager.has_exception
    assert not manager.thread.is_alive()


def test_thread_catching_the_kill_is_killed_again():
    """The exception is raised again while the thread is alive, even if the process catches it."""
    caught = []

    def stubborn():
        while len(caught) < 3:
            try:
                while True:
                    pass
            except SystemExit:
                caught.append(True)

        while True:
            pass

    manager = ProcessManager()
    manager.run(stubborn, .02)

    assert manager.time_outed and len(caught) == 3
    assert not manager.thread.is_alive()


def test_error_of_the_killed_process_is_still_a_time_out():
    """The process raising an error because of the kill is timed out."""
    def failing():
        try:
            while True:
                pass
        finally:
            raise ValueError("killed")

    manager = ProcessManager()

    assert manager.run(failing, .02) is None
    assert manager.time_outed and not manager.has_exception and manager.exception is None


def test_kill_does_not_affect_the_start_and_the_end_of_the_thread(monkeypatch):
    """The exception is raised only in the target method, even if the thread is killed while it starts or ends."""
    escaped = []
    interval = sys.getswitchinterval()

    monkeypatch.setattr(threading, "excepthook", lambda error: escaped.append(error.exc_type))
    sys.setswitchinterval(1e-5)

    try:
        for i in range(1000):
            thread = KillableThread(target=sum, args=(range(i * 7 % 1000),), daemon=True)
            thread.start()
            thread.kill()
            thread.join(2.)

            assert not thread.is_alive()
    finally:
        sys.setswitchinterval(interval)

    assert escaped == []


def test_thread_stuck_in_native_code_is_abandoned(monkeypatch):
    """The time-out does not wait for the native code, and the thread terminates when the native code returns."""
    monkeypatch.setattr(ProcessManager, "KILL_TIMEOUT", .1)

    reached = []

    def stuck():
        time.sleep(1.)
        reached.append(True)

    manager = ProcessManager()
    start_time = time.time()

    with pytest.warns(UserWarning, match="abandoned"):
        manager.run(stuck, .02)

    assert manager.time_outed and time.time() - start_time < .8

    thread = manager.thread

    assert manager.run(lambda: 42, 2.) == 42  # The next process is not affected

    thread.join()

    assert reached == []


# Live Session

def test_live_session_records_each_acceptance_once(tmp_path):
    """Record exactly one acceptance in both the action history and the session log."""
    manager, result = run(tmp_path)
    history = manager.session.action_history

    assert result["TournamentResults"]["Result"] == "Agreement"
    assert sum(isinstance(action, Accept) for action in history) == 1
    assert len(history) == len(manager.session.session_log.to_data_frame("Session"))
    assert result["TournamentResults"]["NumOffer"] == len(history) - 1


@pytest.mark.parametrize("callback, role", [("initiate", "A"), ("act", "A"), ("receive_offer", "A"),
                                            ("receive_offer", "B")])
def test_callback_failure_ends_the_session_with_an_error(tmp_path, callback, role):
    """The agent raising an error is recorded, and the session log is saved."""
    def fail(self, *args, **kwargs):
        raise ValueError("intentional callback failure")

    broken = type("BrokenAgent", (BoulwareAgent,), {callback: fail})
    agents = (broken, ConcederAgent) if role == "A" else (BoulwareAgent, broken)

    _, result = run(tmp_path, *agents, deadline_round=8)
    result = result["TournamentResults"]

    assert result["Result"] == "Error" and result["Who"] == role

    if callback == "initiate":  # The negotiation does not start
        assert result["ElapsedTime"] is None
    else:
        assert 0 <= result["ElapsedTime"] < 10

    assert math.isfinite(result["AgentAUtility"])
    assert (tmp_path / "session.csv").is_file()


@pytest.mark.parametrize("role, act", [
    ("A", lambda self, t: None),
    ("A", lambda self, t: Accept(self.preference.bids[0])),  # Nothing to accept in the first round
    ("B", lambda self, t: self.preference.bids[0]),  # Not an action
], ids=["none", "first_accept", "not_action"])
def test_invalid_action_ends_the_session_with_an_error(tmp_path, role, act):
    """An agent which does not return an action, or accepts before any offer, causes an error."""
    broken = type("InvalidAgent", (BoulwareAgent,), {"act": act})
    agents = (broken, ConcederAgent) if role == "A" else (BoulwareAgent, broken)

    manager, result = run(tmp_path, *agents, deadline_round=8)

    assert result["TournamentResults"]["Result"] == "Error" and result["TournamentResults"]["Who"] == role
    assert len(manager.session.action_history) == (0 if role == "A" else 1)


def test_logging_time_does_not_count_for_the_time_based_deadline(tmp_path):
    """Exclude the time spent by the loggers from the negotiation time."""
    manager, result = run(tmp_path, deadline_time=60, deadline_round=5, loggers=[SlowLogger(str(tmp_path))])
    result = result["TournamentResults"]

    assert manager.session.logger_time >= .05 * result["NumOffer"]
    assert result["ElapsedTime"] < manager.session.logger_time


def test_agent_time_out_is_the_remaining_time_with_the_tolerance(tmp_path, monkeypatch):
    """Kill the agent when it exceeds the deadline with the tolerance instead of a full deadline for each call."""
    monkeypatch.setattr(Session, "TIME_OUT_TOLERANCE", .2)
    start_time = time.time()

    _, result = run(tmp_path, LateAgent, deadline_time=2, deadline_round=None)

    assert result["TournamentResults"]["Result"] == "TimedOut" and result["TournamentResults"]["Who"] == "A"
    assert 2. <= time.time() - start_time < 2.8


# Session Replay

@pytest.mark.parametrize("serializer", [repr, json.dumps])
def test_bid_round_trip_preserves_quotes_and_unicode(serializer):
    """Parse quoted and Unicode bid contents of the supported serializers."""
    content = {"owner's \"choice\"": "O'Reilly \\ desktop — \"blue\""}

    assert SessionReplay.parse_bid(serializer(content)).content == content


@pytest.mark.parametrize("content", ["__import__('pathlib').Path('{marker}').touch()", "['issue', 'a']", "1", "null"])
def test_bid_parser_rejects_expressions_and_non_dictionary_contents(tmp_path, content):
    """Reject the contents which are not an issue-value dictionary without evaluating them."""
    marker = tmp_path / "must-not-exist"

    with pytest.raises((ValueError, SyntaxError)):
        SessionReplay.parse_bid(content.format(marker=marker.as_posix()))

    assert not marker.exists()


def test_session_end_receives_the_replayed_result(tmp_path):
    """Pass the replayed result to the session end callback."""
    run(tmp_path)

    manager, result = run(tmp_path, loggers=[RecordingLogger(str(tmp_path))], replay=True)

    assert isinstance(manager.session, SessionReplay)
    assert result["Recorded"]["Result"] == result["TournamentResults"]["Result"] == "Agreement"


@pytest.mark.parametrize("result", ["Error", "TimedOut", "Failure", None])
@pytest.mark.parametrize("with_logger", [False, True])
def test_replay_keeps_the_recorded_terminal_outcome(tmp_path, result, with_logger):
    """Keep the recorded terminal outcome, and reconstruct a failure if there is no recorded outcome."""
    path = tmp_path / "session.csv"
    log = LogTable(["Session"])
    log.append({"Session": {"Round": 0, "Time": 0., "Who": "A", "Action": "Offer",
                            "BidContent": str(Bid({"issue": "a"}))}})
    log.save(str(path), "CSV")

    parties = [SimpleNamespace(name=name, estimators=[], last_received_bids=[],
                               preference=EditablePreference({"issue": 1.}, {"issue": values}, {"issue": "b"}))
               for name, values in [("A", {"a": 1., "b": .2}), ("B", {"a": .3, "b": 1.})]]
    loggers = [RecordingLogger(str(tmp_path))] if with_logger else []
    original = None if result is None else {"Result": result, "Round": 7, "Time": .37, "Who": "B", "NumOffer": 1}

    output = SessionReplay(*parties, str(path), None, 10, loggers, copy.deepcopy(original)).start()["TournamentResults"]

    if result is None:
        assert output["Result"] == "Failure" and output["NumOffer"] == 1
    else:
        assert {key: output[key] for key in ["Result", "Round", "Time", "NumOffer"]} == \
               {key: original[key] for key in ["Result", "Round", "Time", "NumOffer"]}

    # The reservation bid is the outcome as if it was accepted
    assert output["BidContent"] == {"issue": "b"}

    if result in ("Error", "TimedOut"):  # The agent which caused the error gets zero utility
        assert output["Who"] == "B" and output["AgentBUtility"] == 0. and output["AgentAUtility"] == .2
    else:
        assert output["AgentAUtility"] == .2 and output["AgentBUtility"] == 1.
