"""Tests of an agent: copy to tests/test_<agent>.py, replace the import below and add behaviour tests (see the end).

The checks before the behaviour tests apply to every agent: a session without errors against typical opponents, with
and without learning, no acceptance before an offer, complete offers above the reservation value, and no acceptance
below the reservation value. ``make_preference`` and the seeding come from tests/conftest.py.
"""
import math

import pytest

import nenv
from agents import BoulwareAgent, ConcederAgent, HardHeaded, MICROAgent
from nenv import SessionManager

from my_agents.my_agent import MyAgent  # TODO: your agent

OPPONENTS = [BoulwareAgent, ConcederAgent, HardHeaded, MICROAgent]   #: Time-based, hardliner and tit-for-tat opponents
DOMAIN = "NoNoise_S_OppMed_BalZero_2"                                #: Small real domain for the whole sessions
TIMES = [step / 20 for step in range(21)]                            #: Negotiation times from 0 to 1


@pytest.fixture
def preference(make_preference):
    """Nine bids with the reservation bid (b, y) of utility 0.5."""
    return make_preference({"first": {"a": 0., "b": .5, "c": 1.}, "second": {"x": 0., "y": .5, "z": 1.}},
                           {"first": .5, "second": .5}, reservation_bid={"first": "b", "second": "y"})


def make_agent(preference, opponent_name=None, storage_dir=None):
    """Create the agent as the framework does: the constructor, the storage directory, then ``initiate``."""
    agent = MyAgent(preference, 1000, [])
    agent.storage_dir = storage_dir
    agent.initiate(opponent_name)

    return agent


def run_session(tmp_path, agent_a, agent_b, deadline_round=50, storage_dir=None):
    """Run a real session and return its tournament row."""
    manager = SessionManager(agent_a, agent_b, DOMAIN, None, deadline_round, [], [], storage_dir)

    return manager.run(str(tmp_path / "session.csv"))["TournamentResults"]


def assert_valid_offer(action, preference):
    """The action is an offer of a complete, valid bid that is not worse than the reservation value."""
    assert isinstance(action, nenv.Offer) and not isinstance(action, nenv.Accept)

    for issue in preference.issues:
        assert action.bid[issue] in issue.values

    assert preference.get_utility(action.bid) >= preference.reservation_value - 1e-12


@pytest.mark.parametrize("opponent", OPPONENTS, ids=lambda opponent: opponent.__name__)
@pytest.mark.parametrize("first", [True, False], ids=["first", "second"])
def test_completes_a_session_without_error(tmp_path, opponent, first):
    """Agreement or deadline against each opponent, starting first and second - never Error or TimedOut."""
    agents = (MyAgent, opponent) if first else (opponent, MyAgent)
    result = run_session(tmp_path, *agents)

    assert result["Result"] in ("Agreement", "Failure")
    assert math.isfinite(result["AgentAUtility"]) and math.isfinite(result["AgentBUtility"])


def test_completes_repeated_sessions_with_learning(tmp_path):
    """With the opponent name and a storage directory, the agent can read what it saved in the previous session."""
    for repetition in range(2):
        result = run_session(tmp_path, MyAgent, BoulwareAgent, storage_dir=str(tmp_path / "storage"))

        assert result["Result"] in ("Agreement", "Failure")


def test_does_not_accept_before_receiving_an_offer(preference):
    """Accepting in the first turn is a protocol error."""
    action = make_agent(preference).act(0.)

    assert action is not None and not isinstance(action, nenv.Accept)


def test_offers_complete_bids_above_the_reservation_value(preference):
    """Without any received offer, every offer until the deadline is valid (works without the opponent name)."""
    agent = make_agent(preference)

    for t in TIMES:
        assert_valid_offer(agent.act(t), preference)


def test_never_accepts_below_the_reservation_value(preference):
    """The worst bid (utility 0 < reservation value 0.5) is never accepted, not even at the deadline."""
    agent = make_agent(preference)
    worst = min(preference.bids, key=lambda bid: bid.utility)

    for t in TIMES:
        agent.receive_bid(worst, t)

        assert not isinstance(agent.act(t), nenv.Accept)


# TODO: behaviour tests of your strategy. Derive the expected values by hand, from the paper or from the original
# implementation - never by running the agent and copying its output. Examples:
#
# def test_target_utility_follows_the_concession_curve(preference):
#     agent = make_agent(preference)
#     assert agent.target_utility(0.) == pytest.approx(1.)
#     assert agent.target_utility(1.) == pytest.approx(.6)    # Final target, above the reservation value
#
# def test_accepts_an_offer_better_than_its_next_bid(preference):
#     agent = make_agent(preference)
#     best = max(preference.bids, key=lambda bid: bid.utility)
#     agent.receive_bid(best, .5)
#     assert isinstance(agent.act(.5), nenv.Accept)
