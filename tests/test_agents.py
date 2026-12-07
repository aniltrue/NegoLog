"""Built-in agents: a short real session of each agent, and the details of the original implementations."""
import importlib
import inspect
import json
import math
import random
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

import agents
import nenv
from agents import (Agent007, AgentBuyog, AgentK, AgentLG, AntHeartAgent, BoulwareAgent, Caduceus, Caduceus2015, CBOMAgent,
                    ChargingBoul, ConcederAgent, CUHKAgent, DreamTeam109Agent, ExploitAgent, Gahboninho, HardHeaded,
                    HybridAgent, HybridAgentWithOppModel, IAMhaggler, KBAgent, LinearAgent, LuckyAgent2022,
                    NiceTitForTat, Nozomi, ParsCatAgent, PonPokoAgent, RandomDance, Rubick, SAGAAgent, Yushu)
from agents.AgentBuyog.OpponentInfo import OpponentInfo
from agents.AgentBuyog.Regression import Regression
from agents.Caduceus2015.SaneUtilitySpace import SaneUtilitySpace
from agents.Caduceus2015.UtilFunctions import divide, normalize
from agents.CUHKAgent.OpponentBidHistory import OpponentBidHistory
from agents.HardHeaded.BidSelector import BidSelector
from agents.RandomDance.RandomDance import PlayerData
from agents.SAGA.GeneticAlgorithm import GeneticAlgorithm
from nenv import SessionManager
from nenv.EstimatedPreference import EstimatedPreference
from nenv.Preference import domain_loader
from nenv.utils.LogTable import LogTable
from opponent_models import ClassicFrequencyOpponentModel

AGENTS = [agent for _, agent in inspect.getmembers(agents, inspect.isclass) if issubclass(agent, nenv.AbstractAgent)]

ONE_ISSUE = {"issues": {"x": {"a": 1., "b": .2}}, "issue_weights": {"x": 1.}}
CONSTANT = {"issues": {"x": {"a": 1., "b": 1.}, "y": {"c": 1., "d": 1.}}, "issue_weights": {"x": .5, "y": .5}}


@pytest.fixture
def preference(make_preference):
    """Nine bids with ties and different value names across the two issues."""
    return make_preference({"first": {"a": 0, "b": .5, "c": 1}, "second": {"x": 0, "y": .5, "z": 1}},
                           {"first": .5, "second": .5})


@pytest.fixture
def reservation_preference(make_preference):
    """The nine bids of *preference* with a reservation bid (utility .5) that ties with two other bids."""
    return make_preference({"first": {"a": 0, "b": .5, "c": 1}, "second": {"x": 0, "y": .5, "z": 1}},
                           {"first": .5, "second": .5}, reservation_bid={"first": "a", "second": "z"})

def initiate(agent_type, preference, session_time=1000):
    """Initiate the agent, and seed its own random generators."""
    agent = agent_type(preference, session_time, [])
    agent.initiate("Opponent")

    for value in vars(agent).values():
        if isinstance(value, random.Random):
            value.seed(23)

    return agent


def learning(agent_type, preference, storage, opponent_name="Opponent"):
    """Initiate the agent with learning, i.e., with the opponent name and its storage directory."""
    agent = agent_type(preference, 1000, [])
    agent.storage_dir = str(storage)
    agent.initiate(opponent_name)

    return agent


def run_session(agent_class, tmp_path, deadline_round=10, storage_dir=None):
    """Run a real session of the agent against itself."""
    manager = SessionManager(agent_class, agent_class, "NoNoise_S_OppMed_BalZero_2", None, deadline_round, [], [],
                             storage_dir)

    return manager.run(str(tmp_path / "session.parquet"))["TournamentResults"]


@pytest.mark.parametrize("agent_class", AGENTS, ids=lambda agent_class: agent_class.__name__)
def test_agent_completes_a_real_session(tmp_path, agent_class):
    """Each built-in agent negotiates until an agreement or the deadline without any error."""
    result = run_session(agent_class, tmp_path)

    assert result["Result"] in ("Agreement", "Failure")
    assert math.isfinite(result["AgentAUtility"]) and math.isfinite(result["AgentBUtility"])


@pytest.mark.parametrize("agent_class", AGENTS, ids=lambda agent_class: agent_class.__name__)
def test_agent_session_is_reproducible_with_the_same_seed(tmp_path, agent_class):
    """With the same seed (as each session of a seeded tournament), each built-in agent repeats the same offers."""
    offers = []

    for run in range(2):
        random.seed(7)
        np.random.seed(7)

        path = str(tmp_path / f"session{run}.csv")
        SessionManager(agent_class, agent_class, "NoNoise_S_OppMed_BalZero_2", None, 20, [], []).run(path)

        offers.append(LogTable.load(path, "CSV").to_data_frame("Session")[["Who", "Action", "BidContent"]])

    pd.testing.assert_frame_equal(offers[0], offers[1])


@pytest.mark.parametrize("agent_class", AGENTS, ids=lambda agent_class: agent_class.__name__)
def test_agent_completes_repeated_sessions_with_learning(tmp_path, agent_class):
    """Each built-in agent also negotiates with the opponent name and its storage, using what it saved before."""
    for repetition in range(2):
        result = run_session(agent_class, tmp_path, storage_dir=str(tmp_path / "storage"))

        assert result["Result"] in ("Agreement", "Failure")


@pytest.mark.parametrize("agent_class", AGENTS, ids=lambda agent_class: agent_class.__name__)
def test_agent_never_offers_below_reservation_value(tmp_path, monkeypatch, agent_class):
    """Each built-in agent offers no bid below its reservation value in a real session (a high reservation value)."""
    def load(name):
        preferences = domain_loader(name)

        for preference in preferences:
            preference._reservation_bid = preference.get_bid_at(.75).copy()

        return preferences

    monkeypatch.setattr(importlib.import_module("nenv.SessionManager"), "domain_loader", load)

    path = str(tmp_path / "session.csv")
    SessionManager(agent_class, agent_class, "NoNoise_S_OppHigh_BalZero_1", None, 50, [], []).run(path)

    offers = LogTable.load(path, "CSV").to_data_frame("Session")
    offers = offers[offers["Action"] == "Offer"]
    reservation_a, reservation_b = (preference.reservation_value for preference in load("NoNoise_S_OppHigh_BalZero_1"))

    assert (offers.loc[offers["Who"] == "A", "AgentAUtility"] >= reservation_a - 1e-9).all()
    assert (offers.loc[offers["Who"] == "B", "AgentBUtility"] >= reservation_b - 1e-9).all()


@pytest.mark.parametrize("agent_class", [BoulwareAgent, ConcederAgent, LinearAgent, HybridAgent,
                                         HybridAgentWithOppModel])
def test_agent_offers_the_reservation_bid_at_the_reservation_value(reservation_preference, agent_class):
    """When the target utility falls to the reservation value, the reservation bid itself is offered, not another bid
    with the same utility."""
    agent = initiate(agent_class, reservation_preference)
    agent.p2 = 0.  # The target utility falls below the reservation value at the deadline

    agent.receive_bid(reservation_preference.bids[-1], .99)

    assert agent.act(1.).bid == reservation_preference.reservation_bid


@pytest.mark.parametrize("content, offered", [({"first": "a", "second": "y"}, {"first": "a", "second": "z"}),
                                              ({"first": "b", "second": "y"}, {"first": "b", "second": "y"}),
                                              ({"first": "c", "second": "z"}, {"first": "c", "second": "z"})],
                         ids=["below", "equal", "above"])
def test_make_offer_replaces_a_bid_below_the_reservation_value(reservation_preference, content, offered):
    """make_offer offers the reservation bid instead of a bid below the reservation value, even if the bid has no
    utility, and the bid itself otherwise."""
    agent = initiate(BoulwareAgent, reservation_preference)

    offer = agent.make_offer(nenv.Bid(content))

    assert isinstance(offer, nenv.Offer)
    assert offer.bid == nenv.Bid(offered)


def test_make_offer_keeps_the_bid_without_a_reservation_bid(preference):
    """Without a reservation bid (reservation value 0), make_offer offers any bid."""
    agent = initiate(BoulwareAgent, preference)

    assert agent.make_offer(preference.bids[-1]).bid == preference.bids[-1]


@pytest.mark.parametrize("agent_class", [Caduceus2015, Caduceus, RandomDance])
@pytest.mark.parametrize("profile", [ONE_ISSUE, CONSTANT], ids=["one_issue", "constant"])
def test_agent_handles_single_issue_and_constant_preferences(tmp_path, monkeypatch, make_preference, agent_class,
                                                             profile):
    """Negotiate on a single-issue domain and on a domain where every bid has the same utility."""
    monkeypatch.setattr(importlib.import_module("nenv.SessionManager"), "domain_loader",
                        lambda name: (make_preference(**profile), make_preference(**profile)))

    assert run_session(agent_class, tmp_path)["Result"] in ("Agreement", "Failure")


# Agent007

def test_agent007_offers_the_best_random_bid_until_70_percent(preference):
    """Until 70% of the time, the best of 500 random bids is offered."""
    agent = initiate(Agent007, preference)

    assert agent.act(.5).bid.utility == 1.


@pytest.mark.parametrize("time, utility, accept", [
    (.98, 0., True), (.95, .5, False), (.95, .75, True), (.85, .5, False), (.85, .75, True), (.75, 1., False)])
def test_agent007_acceptance_thresholds(preference, time, utility, accept):
    """Any offer after 97%, above 0.5 after 90% and above 0.6 after 80% of the time."""
    agent = initiate(Agent007, preference)
    agent.receive_bid(preference.get_bid_at(utility), time)

    assert agent.should_accept(time) == accept


def test_agent007_composes_the_bid_from_the_values_good_for_both(make_preference):
    """In an important issue, the own best value among the frequent ones; otherwise, the most frequent value."""
    preference = make_preference({"x": {"a": 1., "b": .8, "c": 0.}, "y": {"d": 1., "e": .5, "f": 0.}},
                                 {"x": .7, "y": .3})
    agent = initiate(Agent007, preference)
    x, y = preference.issues

    agent.offered = {x: {"a": 1, "b": 5, "c": 0}, y: {"d": 0, "e": 1, "f": 5}}
    bid = agent.get_bid()

    assert (bid[x], bid[y]) == ("b", "f")  # x: b is good for both; y: not important, f is the most offered
    assert bid.utility == preference.get_utility(bid)


def test_agent007_counts_both_own_and_received_offers(preference):
    """As in the original, each offered bid is counted, including its own offers."""
    agent = initiate(Agent007, preference)
    received = preference.bids[-1]

    agent.receive_bid(received, .1)
    offered = agent.act(.2).bid

    assert sum(sum(counts.values()) for counts in agent.offered.values()) == 2 * len(preference.issues)
    assert all(agent.offered[issue][value] >= 1 for issue, value in offered)


# AgentBuyog

def test_buyog_initializes_a_uniform_estimated_preference(preference):
    """The opponent information starts from the uniform estimated preference."""
    info = OpponentInfo("Opponent", preference)

    assert isinstance(info.pref, EstimatedPreference)

    for issue in preference.issues:
        assert info.pref[issue] == pytest.approx(.5)
        assert all(info.pref[issue, value] == 1. for value in issue.values)


def test_buyog_regression_fit_reduces_the_weighted_squared_error():
    """Fitting U(t) = U0 + exp(w1) * t^w2 moves the weights towards the concession of the opponent."""
    times = [.1, .2, .3, .4, .5, .6]
    utilities = [.3 + math.exp(.5) * time ** 2 for time in times]  # w1 = .5, w2 = 2

    def error(model):
        return sum((utility - model.feed_forward(time)) ** 2 for time, utility in zip(times, utilities))

    random.seed(1)
    regression = Regression(.3)
    initial_error = error(regression)
    regression.fit(times, utilities, [1.] * len(times), epoch=200, lr=.01)

    assert error(regression) < initial_error


@pytest.mark.parametrize("seed", range(5))
def test_buyog_regression_ignores_the_first_offer_at_the_start(seed):
    """The first offer at t = 0 is the initial utility of the model, so it does not make the weights undefined."""
    times = [0., .1, .2, .3]
    utilities = [.3, .32, .38, .48]

    random.seed(seed)
    regression = Regression(.3)
    regression.fit(times, utilities, [1.] * len(times), epoch=10, lr=.01)

    assert math.isfinite(regression.w1) and math.isfinite(regression.w2)


def test_buyog_reestimates_the_difficulty_of_the_opponent_during_the_session(preference):
    """The Kalai point and the difficulty are updated at every KALAI_UPDATE_INTERVAL offers, not only once."""
    agent = initiate(AgentBuyog, preference)
    interval = AgentBuyog.KALAI_UPDATE_INTERVAL
    updated = []

    for step in range(4 * interval):
        if agent.infoA is not None:
            agent.infoA.agentDifficulty = None

        agent.receive_bid(preference.bids[step % len(preference.bids)], step / 100)

        if agent.infoA.agentDifficulty is not None:
            updated.append(step)

    assert updated == [1, 1 + interval, 1 + 2 * interval, 1 + 3 * interval]  # From the second offer on


# AgentK

def test_agentk_first_offer_sets_the_targets_as_in_the_original(preference):
    """At t = 0, the zero denominator of the ratio gives 2 (as Infinity in Java), and the targets approach the offer."""
    agent = initiate(AgentK, preference)
    bid = preference.get_bid_at(.5)

    p = agent.acceptProbability(bid, 0.)

    assert agent.target == pytest.approx(.995) and agent.bidTarget == pytest.approx(.995)  # 1 - 0.5 * 4 / 400
    assert p == 0.  # 0.5 - 0.995 is lower than 0.1


def test_agentk_acceptance_probability_at_the_deadline(preference):
    """A constant opponent: the deviation is 0, so the estimated maximum is the offered utility."""
    agent = initiate(AgentK, preference)
    bid = preference.get_bid_at(.75)

    agent.acceptProbability(bid, .5)
    p = agent.acceptProbability(bid, 1.)

    ratio = .1 / .25
    target = ratio * .75 + 1 - ratio
    r = target - .75
    target -= r * min(1 / r ** 2, 100.) / 100.

    assert agent.target == pytest.approx(target)
    assert p == pytest.approx(1 / 5 + .75 - target)


def test_agentk_offers_a_received_bid_above_the_target(preference):
    """If a received bid is above the target, it is offered; otherwise a bid above the bidding target is searched."""
    agent = initiate(AgentK, preference)
    received = preference.get_bid_at(.75)
    agent.offeredBidMap[received] = .75
    agent.target = .7

    assert agent.selectBid().bid == received

    agent.target = .8
    agent.bidTarget = .6

    assert preference.get_utility(agent.selectBid().bid) >= .6


# AgentLG

def test_agentlg_opponent_statistics_and_bids_to_offer(preference):
    """The bids above the threshold between the best and the first received utility, and the value statistics."""
    agent = initiate(AgentLG, preference)
    first = preference.get_bid_at(.25)

    agent.receive_bid(first, 0.)
    agent.receive_bid(preference.bids[0], .1)

    assert agent.oppenentsBid.maxUtilityBidForMe == preference.bids[0]
    assert agent.oppenentsBid.getOpponentBidUtility(first) == pytest.approx(2.)  # Each value is offered once
    assert agent.bidChooser.getMyBidsMinUtility() == 1.
    assert [bid.utility for bid in agent.bidChooser.allBids] == [1., .75, .75, .5, .5, .5]  # Above 1 - .75 * .75


def test_agentlg_concedes_one_utility_level_and_repeats_the_offered_bid(make_preference):
    """Before 0.6, it allows the next utility level in each 0.1 of the time; it repeats an offered bid."""
    preference = make_preference({"x": {"a": 1., "b": .9, "c": .8, "d": 0.}}, {"x": 1.})
    agent = initiate(AgentLG, preference)
    agent.receive_bid(preference.get_bid_at(0.), 0.)

    assert agent.act(0.).bid.utility == 1.
    assert agent.act(.05).bid.utility == 1.  # Only the best bid is allowed
    assert agent.bidChooser.getMyBidsMinUtility() == 1.

    agent.act(.2)

    assert agent.bidChooser.numPossibleBids == 1 and agent.bidChooser.getMyBidsMinUtility() == pytest.approx(.9)

    agent.receive_bid(preference.bids[0], .3)

    assert isinstance(agent.act(.3), nenv.Accept)

    agent = initiate(AgentLG, preference)
    agent.receive_bid(preference.bids[0], 0.)
    agent.act(0.)

    assert agent.bidLast


# AntHeartAgent

def test_antheart_concedes_only_when_the_opponent_makes_new_bids(preference):
    """MiCRO: the bids are proposed in decreasing utility while the opponent keeps making new bids."""
    agent = initiate(AntHeartAgent, preference)

    assert agent.act(0.).bid == preference.bids[0]
    assert agent.act(.1).bid == preference.bids[0]  # One proposal, no new bid of the opponent: repeat

    agent.receive_bid(preference.bids[-1], .2)

    assert agent.act(.2).bid == preference.bids[1]


def test_antheart_accepts_an_offer_as_good_as_its_next_proposal(preference):
    """An offer at least as good as the next proposal (and above the reservation value 0) is accepted."""
    agent = initiate(AntHeartAgent, preference)
    agent.receive_bid(preference.bids[0], .1)

    assert isinstance(agent.act(.1), nenv.Accept)


def test_antheart_switches_to_macro_steps_at_the_end(preference, monkeypatch):
    """After 90% of the time, MaCRO starts from the MiCRO index with the MaCRO step."""
    monkeypatch.setattr(AntHeartAgent, "MIN_DOMAIN_SIZE", 0)
    agent = initiate(AntHeartAgent, preference)
    agent.macro_step = 3

    for i, bid in enumerate([preference.bids[-2], preference.bids[-3], preference.bids[-1]]):
        agent.receive_bid(bid, .1 * i)

    agent.micro_index = 1
    agent.bid_index_list = [0]

    assert agent.act(.95).bid == preference.bids[4] and agent.macro_index == 7


@pytest.mark.parametrize("times, agreements, last, last_bids, step", [
    (10, 0, 0, 0, 10), (11, 9, 0, 0, 10), (11, 5, 1, 0, 10), (11, 5, 0, 10, 15), (11, 5, 0, 60, 13), (11, 0, 0, 0, 20)])
def test_antheart_increases_the_macro_step_after_failures(preference, tmp_path, times, agreements, last, last_bids,
                                                          step):
    """After more than 10 negotiations, a failed last negotiation and a low agreement rate increase the step."""
    using_step = 17 if step == 20 else 10
    (tmp_path / "Opponent.json").write_text(json.dumps({"sessions": [{
        "numberOfAgreement": agreements, "numberOfTimes": times, "lastAgreement": last, "numberOfLastBids": last_bids,
        "usingStep": using_step, "roundsAtFinish": 10}]}))

    assert learning(AntHeartAgent, preference, tmp_path).macro_step == step


def test_antheart_saves_the_running_averages_only_with_learning(preference, tmp_path):
    """The averages over the negotiations and the MaCRO step are saved for the opponent."""
    agent = learning(AntHeartAgent, preference, tmp_path)
    agent.act(0.)
    agent.receive_bid(preference.bids[-1], .95)
    agent.terminate(True, "Opponent", 1.)

    saved = json.loads((tmp_path / "Opponent.json").read_text())["sessions"][0]

    assert saved == {"numberOfAgreement": 1, "numberOfLastBids": 1., "roundsAtFinish": 2., "usingStep": 10,
                     "numberOfTimes": 1, "lastAgreement": 1}

    agent = initiate(AntHeartAgent, preference)
    agent.terminate(True, None, 1.)

    assert agent.data_path is None and agent.macro_step == 10


# Caduceus

def test_caduceus_division_by_zero_follows_java():
    """The vector of a zero-utility bid is NaN (Java division), so it is never the closest bid."""
    assert all(math.isnan(value) for value in normalize([0., 0.]))
    assert divide([1., -1.], 0.) == [math.inf, -math.inf]


@pytest.mark.parametrize("profile", [None, ONE_ISSUE, CONSTANT], ids=["small_domain", "one_issue", "constant"])
def test_caduceus_utility_space_starts_uniform_and_normalizes_zero_totals(make_preference, profile):
    """Start uniformly, copy and zero the weights, and normalize zero totals uniformly."""
    reference = nenv.domain_loader("NoNoise_S_OppMed_BalZero_2")[0] if profile is None else make_preference(**profile)
    model = SaneUtilitySpace(reference)

    def assert_uniform():
        for issue in model.issues:
            assert model[issue] == pytest.approx(1. / len(model.issues))
            assert [model[issue, value] for value in issue.values] == pytest.approx([1. / len(issue.values)] *
                                                                                    len(issue.values))

    assert_uniform()

    model.init_copy(reference)

    assert model.issue_weights == reference.issue_weights
    assert model.value_weights == reference.value_weights

    model.init_zero()

    assert all(model[issue] == 0. for issue in model.issues)
    assert all(model[issue, value] == 0. for issue in model.issues for value in issue.values)

    model.normalize()

    assert_uniform()


# CBOMAgent

def test_cbom_agent_offers_unused_bids_in_the_enlarged_window(preference):
    """The window is enlarged until an unused bid is found; the best one for itself is offered before n offers."""
    agent = initiate(CBOMAgent, preference)

    first = agent.act(0.).bid
    second = agent.act(0.).bid

    assert first.utility == 1. and second.utility == .75 and second != first
    assert agent.offered.sum() == 2


def test_cbom_agent_accepts_above_its_lowest_offer(preference):
    """Accept if the received utility is at least the minimum of its offers and the next candidate."""
    agent = initiate(CBOMAgent, preference)
    agent.act(0.)

    agent.receive_bid(preference.get_bid_at(.5), 0.)

    assert isinstance(agent.act(0.), nenv.Offer)  # The lowest offer is 0.75

    agent.receive_bid(preference.get_bid_at(.75), 0.)

    assert isinstance(agent.act(0.), nenv.Accept)


def test_cbom_agent_reoffers_when_all_bids_are_offered(make_preference):
    """When all bids above the reservation value are offered, the previous bids can be offered again."""
    preference = make_preference({"x": {"a": 1., "b": .5, "c": 0.}}, {"x": 1.}, reservation_bid={"x": "b"})
    agent = initiate(CBOMAgent, preference)

    offers = [agent.act(0.).bid.utility for _ in range(4)]

    assert preference.reservation_value == .5
    assert offers[:2] == [1., .5] and all(utility >= .5 for utility in offers)


# ChargingBoul

def test_chargingboul_tolerance_and_utility_goal(make_preference):
    """The tolerance is the smallest gap between the best two weighted values; the goal is Boulware from 1 to 0.5."""
    preference = make_preference({"x": {"a": 1., "b": .6}, "y": {"c": 1., "d": .9, "e": 0.}}, {"x": .4, "y": .6})
    agent = initiate(ChargingBoul, preference)

    assert agent.tolerance == pytest.approx(.06)  # min(0.4 - 0.24, 0.6 - 0.54)
    assert agent.get_utility_goal(0.) == 1.
    assert agent.get_utility_goal(.5) == pytest.approx(.5 + .5 * round(1 - .5 ** 10, 6))
    assert agent.get_utility_goal(1.) == .5

    for bid in agent.get_bids(.7, .5):
        assert .7 - 2.5 * .06 <= bid.utility <= .7 + 2.5 * .06


def test_chargingboul_reproposes_the_best_received_bid(preference, monkeypatch):
    """If the generated bid is not better than the best received bid, the best received bid is re-proposed once."""
    agent = initiate(ChargingBoul, preference)
    good, bad = preference.get_bid_at(.75), preference.get_bid_at(.25)
    monkeypatch.setattr(agent, "make_bid", lambda t: preference.get_bid_at(.5))

    agent.receive_bid(good, .1)
    agent.receive_bid(bad, .2)

    assert agent.act(.2).bid == good
    assert agent.best_received_bid == bad and agent.received_bids == [bad]

    agent.receive_bid(good, .3)

    assert isinstance(agent.act(.3), nenv.Accept)  # The received bid is as good as the re-proposed one


@pytest.mark.parametrize("ubi, aui, strategy, e, min_util", [
    (5, 0, "boulware", .2, .5), (7, 9, "boulware", .05, .5), (4, 2, "hardline", .1, .5), (4, 3, "concede", .1, .4)])
def test_chargingboul_classifies_the_opponent_from_the_saved_indices(preference, tmp_path, ubi, aui, strategy, e,
                                                                     min_util):
    """The saved UBI and AUI of the opponent determine its strategy and the parameters of the next negotiation."""
    (tmp_path / "Opponent.json").write_text(json.dumps({"ubi": ubi, "aui": aui}))
    agent = learning(ChargingBoul, preference, tmp_path)

    assert (agent.opponent_strategy, agent.e, agent.min_util) == (strategy, pytest.approx(e), min_util)
    assert learning(ChargingBoul, preference, tmp_path, "Other").opponent_strategy is None  # First negotiation


def test_chargingboul_saves_the_indices_only_with_learning(preference, tmp_path):
    """UBI counts the halvings with more unique bids on the right; AUI with a higher average utility on the right."""
    agent = learning(ChargingBoul, preference, tmp_path)
    utilities = [0., 0., 0., 0., 0., .25, .5, .75]

    for t, utility in enumerate(utilities):
        agent.receive_bid(preference.get_bid_at(utility) if t >= 4 else preference.bids[-1], t / 10)

    assert agent.summarize_opponent() == (1, 3)

    agent.terminate(False, "Opponent", 1.)

    assert json.loads((tmp_path / "Opponent.json").read_text()) == {"ubi": 1, "aui": 3}

    agent = initiate(ChargingBoul, preference)
    agent.terminate(False, None, 1.)

    assert agent.file_path is None and agent.opponent_strategy is None


def test_chargingboul_concedes_to_a_boulwarish_opponent_near_the_deadline(preference, tmp_path, monkeypatch):
    """Near the deadline, m is lowered to 0.3, and the best received bid is re-proposed if its estimated utility for
    the opponent is lower than 2m."""
    (tmp_path / "Opponent.json").write_text(json.dumps({"ubi": 5, "aui": 0}))
    agent = learning(ChargingBoul, preference, tmp_path)
    best, generated = preference.get_bid_at(.5), preference.bids[0]
    monkeypatch.setattr(agent, "make_bid", lambda t: generated)

    for _ in range(3):
        agent.receive_bid(best, .5)

    assert agent.make_concession(.99) == generated  # The opponent always offers it: estimated utility 1 >= 0.6
    assert agent.min_util == .3

    monkeypatch.setattr(agent.opponent_model.preference, "get_utility", lambda bid: .5)

    assert agent.make_concession(.99) == best
    assert agent.act(.9).bid == generated and agent.act(.99).bid == best  # t > 1 - 0.5^5


# CUHKAgent

@pytest.mark.parametrize("discount, time", [(1., .5), (.9, .2), (.9, .8)])
def test_cuhk_small_domain_concession_follows_the_discount(preference, discount, time):
    """Without discount, the threshold stays at the maximum utility as in the original."""
    agent = initiate(CUHKAgent, preference)
    agent.discountingFactor = discount
    agent.concedeToDiscountingFactor = .5
    agent.reservationValue = .2
    agent.opponentBidHistory.updateOpponentModel(preference.bids[-1], preference, 0.)

    result = agent.BidToOffer(time)

    if discount == 1.:
        expected = 1.
    elif time <= .5:
        minimum = discount / discount ** .5
        expected = 1. - (1. - minimum) * (time / .5) ** 2
    else:
        expected = discount / discount ** time

    assert agent.utilityThreshold == pytest.approx(expected)
    assert result in preference.bids


def test_cuhk_uses_the_normalized_time(preference):
    """The time of the action and the round estimation are in terms of the normalized time."""
    agent = initiate(CUHKAgent, preference)
    agent.act(.125)

    assert agent.timeLeftBefore == agent.timeLeftAfter == .125
    assert agent.maximumTimeOwn == 0

    agent.maximumTimeOfOpponent = .125

    assert agent.estimateRoundLeft(False, .5) == 4


@pytest.mark.parametrize("candidate_count", [199, 200, 201])
def test_cuhk_candidate_sampling_is_with_replacement(preference, monkeypatch, candidate_count):
    """Sample 200 candidates with replacement only if there are at least 200 candidates."""
    calls = []

    class AlwaysFirstRandom:
        def __init__(self, seed=None):
            pass

        def randint(self, low, high):
            calls.append((low, high))
            return low

        def random(self):
            return 0.

        def choice(self, values):
            return values[0]

    monkeypatch.setattr(importlib.import_module("agents.CUHKAgent.OpponentBidHistory").random, "Random",
                        AlwaysFirstRandom)
    history = OpponentBidHistory()
    history.initializeDataStructures(preference)
    best, worst = preference.bids[0], preference.bids[-1]
    history.updateOpponentModel(best, preference, 0.)
    candidates = [worst] * (candidate_count - 1) + [best]

    chosen = history.ChooseBid(candidates, preference)

    assert candidates[-1] == best  # The list of the caller is not shuffled

    if candidate_count < 200:
        assert calls == [] and chosen == best
    else:
        assert calls == [(0, candidate_count - 1)] * 200
        assert chosen == worst  # Repeated draws can omit the unique best bid


# DreamTeam109Agent

@pytest.mark.parametrize("failures, low, accept, light, top", [
    (0, 0, 0, 0, 1 / 300), (1, 1, 0, 1, 1 / 100), (2, 2, 1, 1.1, 1 / 30), (5, 5, 1.1, 1.1, 1 / 30)])
def test_dreamteam109_learns_from_failures_and_low_utilities(preference, tmp_path, failures, low, accept, light, top):
    """The number of failures sets the forced and the light acceptance; low utilities widen the top bids."""
    sessions = [{"utilityAtFinish": 0.} for _ in range(failures)] + \
               [{"utilityAtFinish": .3} for _ in range(max(0, low - failures))]
    (tmp_path / "Opponent.json").write_text(json.dumps({"sessions": sessions}))

    agent = learning(DreamTeam109Agent, preference, tmp_path)

    assert (agent.force_accept_at_remaining_turns, agent.force_accept_at_remaining_turns_light,
            agent.top_bids_percentage) == (accept, light, pytest.approx(top))


def test_dreamteam109_is_a_hardliner_in_the_first_negotiation(preference):
    """Without learning, it never concedes once the duration of a round is estimated."""
    agent = initiate(DreamTeam109Agent, preference)

    assert agent.act(0.).bid == preference.bids[0]

    for t in [.1, .2, .99]:
        agent.receive_bid(preference.bids[-1], t)
        action = agent.act(t)

        assert isinstance(action, nenv.Offer) and action.bid.utility >= agent.min_util

    assert agent.min_util == preference.bids[4].utility  # At least 5 top bids


def test_dreamteam109_concedes_near_the_deadline_after_a_failure(preference, tmp_path):
    """After failures, it offers the best received bid and accepts in its top 20% in the last rounds."""
    (tmp_path / "Opponent.json").write_text(json.dumps({"sessions": [{"utilityAtFinish": 0.}] * 2}))
    agent = learning(DreamTeam109Agent, preference, tmp_path)
    best, worst = preference.get_bid_at(.25), preference.bids[-1]

    for t in [.6, .7, .8]:
        agent.receive_bid(best if t == .6 else worst, t)
        agent.act(t)

    assert agent.avg_time == pytest.approx(.2 / 3)
    assert agent.act(.75 + .01).bid == best  # After 1 - 5 * 1.1 * avg_time

    agent.receive_bid(worst, .95)

    assert isinstance(agent.act(.95), nenv.Accept)  # After 1 - 1 * avg_time


def test_dreamteam109_saves_the_outcome_only_with_learning(preference, tmp_path):
    """The utility of the agreement (0 without it) is saved with the parameters of the session."""
    agent = learning(DreamTeam109Agent, preference, tmp_path)
    offer = agent.act(0.).bid
    agent.terminate(True, "Opponent", .5)

    session = json.loads((tmp_path / "Opponent.json").read_text())["sessions"][0]

    assert session["utilityAtFinish"] == offer.utility == 1. and session["didAccept"] is False
    assert session["progressAtFinish"] == .5 and session["isGood"] is True

    agent = initiate(DreamTeam109Agent, preference)
    agent.terminate(False, None, 1.)

    assert agent.data_path is None


# ExploitAgent

def test_exploit_agent_goals_and_strict_acceptance(preference):
    """The goals move on a quarter circle, and only the offers above the own goal are accepted."""
    agent = initiate(ExploitAgent, preference)

    assert agent.get_util_goals(0.) == pytest.approx((1., 0.))
    assert agent.get_util_goals(1.) == pytest.approx((math.cos(.3 * math.pi), math.sin(.3 * math.pi)))

    agent.receive_bid(preference.bids[0], 0.)

    assert isinstance(agent.act(0.), nenv.Offer)  # The utility 1 is not higher than the goal 1

    agent.receive_bid(preference.get_bid_at(.75), 1.)

    assert isinstance(agent.act(1.), nenv.Accept)


def test_exploit_agent_scores_the_opponent_utility_after_the_first_offer(preference):
    """Without a received offer, the closest bid to the own goal is selected; then the estimated opponent utility."""
    agent = initiate(ExploitAgent, preference)

    assert agent.act(0.).bid.utility == 1.

    for _ in range(3):
        agent.receive_bid(preference.bids[-1], .5)

    my_goal, opp_goal = agent.get_util_goals(.5)
    bid = agent.act(.5).bid
    score = (my_goal - bid.utility) ** 2 + (agent.opponent_model.preference.get_utility(bid) - opp_goal) ** 2

    assert score == pytest.approx(min((my_goal - other.utility) ** 2 +
                                      (agent.opponent_model.preference.get_utility(other) - opp_goal) ** 2
                                      for other in preference.bids))


def test_exploit_agent_adapts_alpha_to_the_previous_outcome(preference, tmp_path):
    """Alpha starts from 10, and increases after an agreement and decreases after a failure with the same opponent."""
    alphas = []

    for is_accepted in [True, True, False]:
        agent = learning(ExploitAgent, preference, tmp_path)
        alphas.append(agent.alpha)
        agent.terminate(is_accepted, "Opponent", 1.)

    assert alphas == [10, 11, 12]
    assert learning(ExploitAgent, preference, tmp_path).alpha == 11
    assert learning(ExploitAgent, preference, tmp_path, "Other").alpha == 10
    assert json.loads((tmp_path / "Opponent").read_text()) == [[10, True], [11, True], [12, False], ]


def test_exploit_agent_uses_the_initial_alpha_without_learning_or_at_time_zero(preference, tmp_path):
    """Without learning, nothing is saved. Alpha 0 and the time 0 use the initial alpha as the original."""
    agent = initiate(ExploitAgent, preference)
    agent.terminate(True, None, 1.)

    assert agent.alpha == 10 and agent.data_path is None

    agent.alpha = -1

    assert agent.get_util_goals(0.) == pytest.approx((1., 0.))

    agent.alpha = 0

    assert agent.get_util_goals(.5) == pytest.approx((math.cos(.3 * math.pi * .5 ** 10),
                                                      math.sin(.3 * math.pi * .5 ** 10)))


def bid_of(preference, utility):
    """The first bid with the given utility."""
    return next(bid for bid in preference.bids if bid.utility == utility)


@pytest.mark.parametrize("last_offer, accepted", [(.25, False), (.75, True)])
def test_cuhk_concedes_to_the_best_offer_of_the_opponent_when_the_discount_makes_waiting_costly(preference,
                                                                                               last_offer, accepted):
    """Late in a discounted session, accept an offer close to the opponent's best one; otherwise, offer the
    opponent's best bid back."""
    agent = initiate(CUHKAgent, preference)
    agent.discountingFactor = .5
    agent.concedeToDiscountingFactor = .5
    best = bid_of(preference, .75)

    agent.receive_bid(best, .899)
    agent.act(.899)
    agent.receive_bid(bid_of(preference, last_offer), .9)
    action = agent.act(.9)

    if accepted:
        assert isinstance(action, nenv.Accept)
    else:
        assert isinstance(action, nenv.Offer) and action.bid == best and agent.toughAgent


# Gahboninho

def test_gahboninho_learns_the_bids_from_the_first_offer(make_preference):
    """The bids consist of the values at least as good as the values of the first received offer."""
    preference = make_preference({"x": {"a": 1., "b": .5, "c": 0.}, "y": {"d": 1., "e": .4, "f": 0.}},
                                 {"x": .6, "y": .4})
    agent = initiate(Gahboninho, preference)

    agent.receive_bid(nenv.Bid({"x": "b", "y": "e"}), 0.)

    assert sorted(agent.IM.relevantValuesPerIssue[preference.issues[0]]) == ["a", "b"]
    assert sorted(agent.IM.relevantValuesPerIssue[preference.issues[1]]) == ["d", "e"]
    assert agent.IM.EffectiveDomainBids == 4 and len(agent.IM.Bids) == 4
    assert agent.IM.NoiseDecreaseRate == .003
    assert agent.act(0.).bid == preference.bids[0]  # The best bid until the opponent makes two offers


def test_gahboninho_target_utility_phases(preference):
    """The first target is 1; the target changes by at most 0.005 upwards; the agent offers the best received bid
    in the frenzy phase."""
    agent = initiate(Gahboninho, preference)

    assert agent.IM.GetNextRecommendedOfferUtility(.5) == 1.

    agent.IM.PrevRecommendation = .9

    assert agent.IM.GetNextRecommendedOfferUtility(.5) == pytest.approx(.905)

    agent.IM.BestEverOpponentBidUtil = .75
    agent.IM.BestEverOpponentBid = preference.get_bid_at(.75)

    assert agent.IM.GetNextRecommendedOfferUtility(.9999) == pytest.approx(.75)  # No limit on the decrease
    assert agent.IM.InFrenzy and agent.IM.CompromosingFactor == .92


def test_gahboninho_noise_increases_when_the_opponent_does_not_concede(preference):
    """After 20 offers, the noise is updated: it increases since the opponent does not offer better bids."""
    agent = initiate(Gahboninho, preference)
    bid = preference.get_bid_at(.5)

    agent.receive_bid(bid, 0.)

    for step in range(21):
        agent.receive_bid(bid, step / 100)

    assert agent.IM.CountdownToStatisticsRefreshing == 20
    assert agent.IM.Noise == pytest.approx(.4 + agent.IM.NoiseDecreaseRate)  # The first evaluation is 0


# HardHeaded

def test_hardheaded_learns_with_classic_frequency_model(preference):
    """HardHeaded learns the opponent via Classic Frequency Opponent Model."""
    agent = initiate(HardHeaded, preference)
    first = preference.bids[-1].copy()
    second = first.copy()
    second[preference.issues[1]] = "z"

    agent.receive_bid(first, .1)
    agent.receive_bid(second, .2)

    assert isinstance(agent.opponent_model, ClassicFrequencyOpponentModel)

    estimated = agent.opponent_model.preference

    assert estimated[preference.issues[0]] == pytest.approx(.6 / 1.1)
    assert estimated[preference.issues[1]] == pytest.approx(.5 / 1.1)
    assert estimated[preference.issues[1], "z"] == pytest.approx(1.)


def test_hardheaded_concession_floor_is_not_below_reservation_value(make_preference):
    """A reservation value above the default minimum bid utility (0.585) becomes the floor of the concession."""
    preference = make_preference({"first": {"a": 0, "b": .5, "c": 1}, "second": {"x": 0, "y": .5, "z": 1}},
                                 {"first": .5, "second": .5}, reservation_bid={"first": "c", "second": "y"})
    agent = initiate(HardHeaded, preference)

    assert agent.minUtil == agent.MINIMUM_BID_UTILITY == preference.reservation_value == .75


def test_hardheaded_bid_selector_retains_all_combinations_and_ties(preference):
    """Distinct utility keys retain all bids even when their utilities tie."""
    selector = BidSelector(preference)

    assert len(selector.BidList) == 9
    assert set(selector.BidList.values()) == set(preference.bids)
    assert sum(preference.get_utility(bid) == .5 for bid in selector.BidList.values()) == 3


def test_hardheaded_bid_search_window_uses_fixed_tolerance(preference, monkeypatch):
    """Search the bids around the target utility with the fixed tolerance."""
    agent = initiate(HardHeaded, preference)

    assert agent.UTILITY_TOLERANCE == pytest.approx(.01)

    agent.act(0.)
    agent.receive_bid(preference.bids[-1], .1)
    monkeypatch.setattr(agent, "get_p", lambda t: .1)

    action = agent.act(.2)

    selected = [action.bid] + [bid for _, bid in agent.offerQueue]

    assert {preference.get_utility(bid) for bid in selected} == {.75}


def test_hardheaded_fallback_uses_its_float_random_stream(preference, monkeypatch):
    """The fallback offer is selected via floor(n * random()) as in the original."""
    agent = initiate(HardHeaded, preference)
    opening = agent.act(0.)
    agent.receive_bid(preference.bids[-1], .1)
    calls = []

    def draw():
        calls.append(True)
        return .25

    monkeypatch.setattr(agent.random100, "random", draw)
    monkeypatch.setattr(agent.random100, "choice", lambda values: pytest.fail("Unexpected discrete RNG draw"))
    monkeypatch.setattr(agent, "get_p", lambda t: 1.)

    action = agent.act(.2)

    assert calls == [True]
    assert action.bid == opening.bid


# HybridAgent

def test_hybrid_concession_curve_uses_the_updated_parameters(preference):
    """HybridAgent concedes from 0.8 at the half of the deadline to 0.6 at the deadline."""
    agent = initiate(HybridAgent, preference)

    assert (agent.p1, agent.p2) == (.8, .6)
    assert agent.time_based(.5) == pytest.approx(.8)
    assert agent.time_based(1.) == pytest.approx(.6)


@pytest.mark.parametrize("domain_size, p2, window", [
    (449, .8, .1), (450, .775, .09), (1499, .775, .09),
    (1500, .75, .08), (4499, .75, .08), (4500, .725, .07),
    (17999, .725, .07), (18000, .70, .06), (32999, .70, .06),
    (33000, .675, .05),
])
def test_hybrid_opponent_variant_domain_boundaries(preference, domain_size, p2, window):
    """The final target utility and the window depend on the domain size."""
    preference._bids = [preference.bids[0]] * domain_size  # Only the length is used, no large domain is built

    agent = initiate(HybridAgentWithOppModel, preference)

    assert agent.p2 == p2
    assert agent.window_lower_bound == agent.window_upper_bound == window
    assert agent.time_based(1.) == pytest.approx(p2)


def test_hybrid_opponent_variant_preserves_reservation_floor(preference):
    """The final target utility is not lower than the reservation value."""
    preference._reservation_bid = preference.bids[0].copy()

    agent = initiate(HybridAgentWithOppModel, preference)

    assert agent.p2 == preference.reservation_value == preference.bids[0].utility


def test_hybrid_opponent_variant_searches_no_bid_below_reservation_value(make_preference):
    """The bid search window around a target near the reservation value excludes the bids below it."""
    preference = make_preference({"x": {"a": 1., "b": .55, "c": .5}}, {"x": 1.}, reservation_bid={"x": "b"})
    agent = initiate(HybridAgentWithOppModel, preference)

    bids = agent.get_bids_at_circle(preference.get_bid_at(.6), agent.opponent_model.preference)

    assert bids and all(bid.utility >= preference.reservation_value for bid in bids)


# IAMhaggler

def test_iamhaggler_offers_the_reservation_bid_when_its_target_is_below_it(reservation_preference, monkeypatch):
    """When the target window is below the reservation value, the reservation bid itself is offered."""
    agent = initiate(IAMhaggler, reservation_preference)
    monkeypatch.setattr(agent, "getTarget", lambda utility, t: .1)

    agent.receive_bid(reservation_preference.bids[-1], .5)

    assert agent.act(.5).bid == reservation_preference.reservation_bid


@pytest.mark.parametrize("first_time", [1. / 32, .25, .75])
def test_iamhaggler_first_response_after_slot_zero_waits_for_observed_history(first_time):
    """The regression starts after the first time slot of the opponent is closed."""
    reference, _ = nenv.domain_loader("NoNoise_S_OppMed_BalZero_2")
    agent = initiate(IAMhaggler, reference, 32)

    assert isinstance(agent.act(0.), nenv.Offer)

    agent.receive_bid(reference.bids[-1], first_time)
    response = agent.act(first_time)

    assert isinstance(response, nenv.Offer) and response.bid in reference.bids
    assert agent.previousTargetUtility == pytest.approx(1. - first_time / 2.)
    assert agent.opponentTimes == agent.opponentUtilities == []

    agent.receive_bid(reference.bids[-1], first_time + 1. / 36)
    later = agent.act(first_time + 1. / 36)

    assert isinstance(later, (nenv.Offer, nenv.Accept)) and later.bid in reference.bids
    assert len(agent.opponentTimes) == len(agent.opponentUtilities) == 1
    assert math.isfinite(agent.previousTargetUtility)
    assert np.isfinite(agent.means).all() and np.isfinite(agent.variances).all()


# KBAgent

def test_kbagent_rank_is_the_order_over_the_number_of_offers(preference):
    """Eq. 2: The rank is the ascending order of the utility over the number of offers, and the ties share a rank."""
    agent = initiate(KBAgent, preference)

    assert agent.rank(np.array([0., .25, .25, .5, 1.])) == pytest.approx([.2, .6, .6, .8, 1.])


def test_kbagent_acceptance_probability_is_the_ratio_of_lower_acceptable_offers(preference):
    """Q(o): The ratio of the acceptable offers with a lower rank, e.g., 2 of 5 as in the example of the paper."""
    agent = initiate(KBAgent, preference)
    agent.acceptable_ranks = np.array([.2, .4, .6, .8, 1.])
    agent.acceptable_counts = np.array([0, 1, 2, 3, 4, 5])

    assert agent.acceptance_probability(.5) == pytest.approx(.4)
    assert agent.acceptance_probability(.1) == 0.
    assert agent.acceptance_probability(1.1) == 1.


def test_kbagent_uses_the_same_domain_in_the_kb_otherwise_pools_all(preference):
    """In a KB domain, only the sessions where the opponent plays the other role are used; otherwise all sessions."""
    profile_a, _ = domain_loader("JobCandidate_LongTerm")

    with open(inspect.getfile(KBAgent).replace("KBAgent.py", "kb.json")) as f:
        kb = json.load(f)

    def average(records):
        ranks = np.concatenate([record["agreements"][0] for record in records])
        counts = np.concatenate([record["agreements"][1] for record in records])

        return np.sum(ranks * counts) / counts.sum()

    assert initiate(KBAgent, profile_a).expected_opp_avg == pytest.approx(average([kb["JobCandidate_LongTerm/B"]]))
    assert initiate(KBAgent, preference).expected_opp_avg == pytest.approx(average(kb.values()))


def test_kbagent_offer_list_follows_listing_1(make_preference):
    """The list starts with the best QOValue and adds only the offers increasing the opponent rank above the status
    quo; the concession rate reaches ExpectedOppAvg at 80% of the periods."""
    preference = make_preference({"x": {"a": 1., "b": .7, "c": .3, "d": 0.}, "y": {"e": 1., "f": .5, "g": 0.}},
                                 {"x": .6, "y": .4}, reservation_bid={"x": "d", "y": "f"})
    agent = initiate(KBAgent, preference)

    for bid in [preference.bids[-1]] * 3 + [preference.bids[-2]]:  # The opponent model learns opposite preferences
        agent.receive_offer(bid, .1)

    agent.update_strategy()

    opp_ranks = agent.rank(np.array([agent.opponent_model.preference.get_utility(bid) for bid in preference.bids]))

    assert len(agent.offer_list) > 1
    assert all(opp_ranks[i] < opp_ranks[j] for i, j in zip(agent.offer_list, agent.offer_list[1:]))
    assert all(agent.utilities[i] > preference.reservation_value for i in agent.offer_list[1:])

    index = next(k for k, i in enumerate(agent.offer_list) if k > 0 and opp_ranks[i] > agent.expected_opp_avg)

    assert agent.concession_rate == pytest.approx(index / (.8 * 20))


def test_kbagent_thresholds_via_backward_induction(make_preference):
    """Eq. 4-7: Any offer above the status quo in the last period; otherwise, the expected utility of the next offer
    with Q(o) and the expected utility of the next period."""
    preference = make_preference({"x": {"a": 1., "b": .7, "c": .3, "d": 0.}, "y": {"e": 1., "f": .5, "g": 0.}},
                                 {"x": .6, "y": .4}, reservation_bid={"x": "d", "y": "f"})
    agent = initiate(KBAgent, preference)
    agent.receive_offer(preference.bids[-1], .1)
    agent.update_strategy()

    opp_ranks = agent.rank(np.array([agent.opponent_model.preference.get_utility(bid) for bid in preference.bids]))
    probabilities = np.interp(opp_ranks, np.linspace(0., 1., agent.GRID_SIZE), agent.density[19])
    expected = np.sum(probabilities / probabilities.sum() * np.maximum(agent.utilities, agent.thresholds[19]))

    offer = agent.offer_of(19)
    q = agent.acceptance_probability(opp_ranks[offer])

    assert agent.thresholds[19] == preference.reservation_value
    assert agent.thresholds[18] == pytest.approx(q * agent.utilities[offer] + (1. - q) * expected)


def test_kbagent_offers_the_list_and_accepts_above_the_threshold(preference):
    """It proposes the first offer of the list in the first period, and accepts any offer in the last period."""
    agent = initiate(KBAgent, preference)

    assert agent.act(0.).bid == preference.bids[agent.offer_list[0]]

    agent.receive_bid(preference.bids[-1], .99)

    assert isinstance(agent.act(.99), nenv.Accept)


# LuckyAgent2022

@pytest.mark.parametrize("utility, expected_min, expected_e", [
    (.8, .625, .025),     # Poor agreement: concede less
    (0., .575, .075),     # Failure: concede more
    (.97, .6, .05)])      # Good agreement: keep the parameters
def test_lucky_agent_adapts_the_parameters_to_the_previous_outcome(preference, tmp_path, utility, expected_min,
                                                                   expected_e):
    """After a single negotiation with the opponent, the parameters are updated based on its outcome."""
    (tmp_path / "m_data_Opponent").write_text(json.dumps({"Opponent": [[utility, .6, .05]]}))
    (tmp_path / "c_data_Opponent").write_text(json.dumps({"Opponent": 0}))

    agent = learning(LuckyAgent2022, preference, tmp_path)

    assert (agent.min, agent.e) == (pytest.approx(expected_min), pytest.approx(expected_e))
    assert agent.good_agreement_u == pytest.approx(.94)


def test_lucky_agent_saves_the_agreement_and_the_parameters(preference, tmp_path):
    """The utility of the agreement (0 without it) and the parameters are appended to the data of the opponent."""
    agent = learning(LuckyAgent2022, preference, tmp_path)

    assert (agent.min, agent.e) == (.6, .05)  # First negotiation

    agent.receive_bid(preference.get_bid_at(.75), .5)
    agent.accepted = True
    agent.terminate(True, "Opponent", .5)

    agent = learning(LuckyAgent2022, preference, tmp_path)
    agent.terminate(False, "Opponent", 1.)

    saved = json.loads((tmp_path / "m_data_Opponent").read_text())["Opponent"]

    assert saved[0] == [.75, .6, .05]
    assert saved[1][0] == 0. and saved[1][1:] == [pytest.approx(.625), pytest.approx(.025)]
    assert set(json.loads((tmp_path / "c_data_Opponent").read_text())) == {"Opponent"}


def test_lucky_agent_does_not_save_without_learning(preference, tmp_path, monkeypatch):
    """Without learning, the default parameters are used and nothing is saved."""
    (tmp_path / "work").mkdir()
    monkeypatch.chdir(tmp_path / "work")
    agent = initiate(LuckyAgent2022, preference)
    agent.terminate(False, None, 1.)

    assert (agent.min, agent.e, agent.other) == (.6, .05, None)
    assert list((tmp_path / "work").iterdir()) == []


# NiceTitForTat

def test_nice_tit_for_tat_checks_acceptance_permission_first(preference, monkeypatch):
    """The acceptance condition is not checked if the agent cannot accept."""
    agent = initiate(NiceTitForTat, preference)
    agent.act(0.)
    agent.receive_bid(preference.bids[-1], .1)
    monkeypatch.setattr(agent, "can_accept", lambda: False)
    monkeypatch.setattr(agent, "isAcceptable", lambda *args: pytest.fail("Acceptance check without permission"))

    assert isinstance(agent.act(.2), nenv.Offer)


def test_nice_tit_for_tat_estimated_nash_matches_exhaustive_search(preference):
    """The estimated Nash point is the bid maximizing the product of the utilities."""
    agent = initiate(NiceTitForTat, preference)

    for step, bid in enumerate([preference.bids[-1], preference.bids[-2], preference.bids[-1]]):
        agent.receive_bid(bid, step / 10)

    estimated = agent.opponent_model.preference
    best = max(preference.bids, key=lambda bid: bid.utility * estimated.get_utility(bid))

    assert agent.get_estimated_nash_utility() == pytest.approx(best.utility)


def test_nice_tit_for_tat_updates_nash_on_every_eligible_turn(preference, monkeypatch):
    """The Nash point is updated on each turn except the deadline."""
    agent = initiate(NiceTitForTat, preference)
    agent.receive_bid(preference.bids[-1], .1)
    agent.myNashUtility = .7
    monkeypatch.setattr(agent.random100, "random", lambda: .99)
    update = agent.update_my_nash_utility
    calls = []

    def record_update():
        calls.append(True)
        return update()

    monkeypatch.setattr(agent, "update_my_nash_utility", record_update)

    agent.chooseCounterBid(.2)
    agent.chooseCounterBid(.3)

    assert calls == [True, True]

    agent.chooseCounterBid(1.)

    assert calls == [True, True]


def nice_tit_for_tat_late(preference, offers):
    """NiceTitForTat after receiving the given (utility, time) offers."""
    agent = initiate(NiceTitForTat, preference)

    for utility, time in offers:
        agent.receive_bid(bid_of(preference, utility), time)

    return agent


@pytest.mark.parametrize("offers, accepted", [
    ([(.25, .5), (.5, .985)], True),                    # No better offer in the remaining time to wait for
    ([(.75, .982), (.5, .985)], False),                 # A better offer was received in the last window
    ([(.5, .981 + i * .0008) for i in range(10)], True),
    ([(.5, .981 + i * .0008) for i in range(11)], False),   # The opponent still makes many offers
])
def test_nice_tit_for_tat_end_game_acceptance_expects_a_better_offer(preference, offers, accepted):
    """After 98% of the time, accept a worse offer than the planned bid unless a better offer is expected."""
    agent = nice_tit_for_tat_late(preference, offers)

    assert agent.isAcceptable(bid_of(preference, .75), .99) == accepted
    assert not agent.isAcceptable(bid_of(preference, .75), .97)


def test_nice_tit_for_tat_offers_the_best_bid_of_the_opponent_instead_of_accepting_at_most_four_times(preference):
    """Instead of accepting, offer the best bid of the opponent back while it is better than its last offer."""
    agent = nice_tit_for_tat_late(preference, [(.75, .5), (.5, .985), (.5, .986)])

    actions = [agent.makeAcceptAction(.99) for _ in range(5)]

    assert [action.bid for action in actions[:4]] == [bid_of(preference, .75)] * 4
    assert all(isinstance(action, nenv.Offer) for action in actions[:4])
    assert isinstance(actions[4], nenv.Accept)


# Nozomi

def test_nozomi_value_moves(make_preference):
    """Approach moves one value towards the opponent's value; compromise lowers to the next best value."""
    preference = make_preference({"x": {"a": 1., "b": .2, "c": .6, "d": 0.}}, {"x": 1.})
    agent = initiate(Nozomi, preference)
    x = preference.issues[0]

    assert agent.getApproachValue(x, "a", "d") == "b" and agent.getApproachValue(x, "d", "a") == "c"
    assert agent.getCompromiseValue(x, "a") == "c" and agent.getCompromiseValue(x, "d") == "d"
    assert agent.getHigherValue(x, "b") == "c" and agent.getLowerValue(x, "c") == "b"
    assert agent.getHigherValue(x, "a") == "a" and agent.getLowerValue(x, "d") == "d"


def test_nozomi_accepts_better_offers_and_restores_the_closest_offer(preference):
    """Accept an offer at least as good as the previous offer; the restore bid is the closest to the best received."""
    agent = initiate(Nozomi, preference)

    assert agent.act(0.).bid == preference.bids[0]

    best_received = preference.get_bid_at(.5)
    agent.receive_bid(best_received, .1)

    assert isinstance(agent.act(.1), nenv.Offer)  # The best bid in the first response
    assert agent.maxUtilityPartnerBid == best_received

    agent.minGap = len(preference.issues)
    agent.updateRestoreBid(preference.bids[0])
    agent.updateRestoreBid(best_received)

    assert agent.restoreBid == best_received and agent.minGap == 0.
    assert agent.isAccept(preference.bids[0], .2)


# ParsCat

@pytest.mark.parametrize("time, threshold", [(.1, .96), (.3, .92), (.45, .92), (.55, .85), (.65, .9), (.75, .85),
                                             (.85, .75), (.92, .68), (.98, .62)])
def test_pars_cat_acceptance_threshold_follows_the_time_phases(preference, time, threshold):
    """An offer is accepted if its utility reaches the threshold of the current time phase."""
    agent = initiate(ParsCatAgent, preference)
    agent.receive_bid(preference.bids[-1], time)

    assert agent.isAcceptable(threshold + .005, 1., time)
    assert not agent.isAcceptable(threshold - .005, 1., time)


def test_pars_cat_accepts_an_offer_equal_to_its_own_offer(preference):
    """An offer with the same utility as its own offer is accepted at any time."""
    agent = initiate(ParsCatAgent, preference)
    agent.receive_bid(preference.bids[-1], .1)

    assert agent.isAcceptable(.4, .4, .1)


# PonPoko

@pytest.mark.parametrize("pattern", range(5))
def test_ponpoko_selects_one_of_five_patterns(preference, monkeypatch, pattern):
    """PonPoko selects one of its five concession patterns at the beginning."""
    calls = []

    def choose_pattern(low, high):
        calls.append((low, high))
        return pattern

    monkeypatch.setattr(importlib.import_module("agents.PonPoko.PonPoko").random, "randint", choose_pattern)
    agent = initiate(PonPokoAgent, preference)

    assert calls == [(0, 4)] and agent.pattern == pattern
    assert isinstance(agent.act(0.), nenv.Offer)


# RandomDance

@pytest.mark.parametrize("profile", ["NoNoise_S_OppMed_BalZero_2", "S_OppMed_BalMed_1", CONSTANT],
                         ids=["balanced", "unbalanced", "constant"])
def test_randomdance_self_utility_keeps_the_bids(make_preference, profile):
    """The self utility model is the normalized utility, and the bids of the preference are not changed."""
    reference = nenv.domain_loader(profile)[0] if isinstance(profile, str) else make_preference(**profile)
    original_bids = [bid.copy() for bid in reference.bids]
    original_utilities = [bid.utility for bid in reference.bids]
    minimum = reference.bids[-1].utility
    model = PlayerData(reference.issues, 1.)

    model.SetMyUtility(reference)

    assert reference.bids == original_bids
    assert [bid.utility for bid in reference.bids] == original_utilities

    for bid in reference.bids:
        expected = 1. if minimum == 1. else (bid.utility - minimum) / (1. - minimum)

        assert model.GetUtility(bid) == pytest.approx(expected)


# Rubick

def record_choices(monkeypatch):
    """Record the candidates of each random choice of Rubick, and choose the first one."""
    choices = []

    def choose_first(candidates):
        choices.append(list(candidates))
        return candidates[0]

    monkeypatch.setattr(importlib.import_module("agents.Rubick.Rubick").random, "choice", choose_first)

    return choices


def test_rubick_selects_values_from_the_current_issue(preference, monkeypatch):
    """Each opponent only selects the values of the current issue."""
    agent = initiate(Rubick, preference, 180)
    agent.frequentValuesList0 = [{"a": 2, "b": 1, "c": 0}, {"x": 3, "y": 1, "z": 0}]
    agent.frequentValuesList1 = [{"a": 0, "b": 1, "c": 3}, {"x": 0, "y": 2, "z": 4}]
    choices = record_choices(monkeypatch)

    agent.extractOpponentPreferences()

    assert choices == [["a", "b"], ["b", "c"], ["x", "y"], ["y", "z"]]
    assert agent.opp0bag == ["a", "x"]
    assert agent.opp1bag == ["b", "y"]


def test_rubick_candidate_threshold_uses_the_median(preference, monkeypatch):
    """Skewed counts distinguish the median rule of the original from the mean."""
    agent = initiate(Rubick, preference, 180)
    agent.frequentValuesList0 = [{"a": 0, "b": 0, "c": 9}, {"x": 0, "y": 2, "z": 9}]
    agent.frequentValuesList1 = [{"a": 1, "b": 1, "c": 20}, {"x": 0, "y": 3, "z": 10}]
    choices = record_choices(monkeypatch)

    agent.extractOpponentPreferences()

    assert choices == [["a", "b", "c"], ["a", "b", "c"], ["y", "z"], ["y", "z"]]


@pytest.mark.parametrize("party_count, expected_calls", [(1, 0), (2, 1), (3, 1)])
def test_rubick_history_analysis_supports_two_parties(preference, monkeypatch, party_count, expected_calls):
    """The history is analyzed in a bilateral negotiation."""
    agent = initiate(Rubick, preference, 180)
    bid = agent.preference.bids[0]
    agent.history = [bid]
    agent.parties = [f"Party{i}" for i in range(party_count)]
    calls = []
    monkeypatch.setattr(agent, "BidResolver", lambda bid, party: None)
    monkeypatch.setattr(agent, "sortPartyProfiles", lambda party: None)
    monkeypatch.setattr(agent, "analyzeHistory", lambda: calls.append(True))

    agent.receive_offer(bid, .5)

    assert len(calls) == expected_calls



def test_rubick_orders_the_parties_by_their_turns(preference, tmp_path):
    """The opponent is the first party if it starts the negotiation, as the party IDs in Genius."""
    first = learning(Rubick, preference, tmp_path, "Other")
    first.act(0.)
    first.receive_bid(preference.bids[-1], .1)

    second = learning(Rubick, preference, tmp_path, "Other")
    second.receive_bid(preference.bids[-1], .1)

    assert first.parties == ["RubickAgent", "Other"] and second.parties == ["Other", "RubickAgent"]
    assert first.opponentNames[0] == second.opponentNames[0] == "Other"


def test_rubick_takes_the_best_utility_of_the_matching_history(preference):
    """The highest utility offered by the opponent in the matching negotiations becomes its acceptance limit."""
    agent = initiate(Rubick, preference)
    agent.parties, agent.opponentNames = ["RubickAgent", "Opponent"], ["Opponent", ""]
    agent.history = [
        {"utilities": [["RubickAgent", 1.], ["Opponent", .4], ["RubickAgent", .9], ["Opponent", .6]]},
        {"utilities": [["Opponent", .9], ["RubickAgent", 1.]]},         # Other order: skipped
        {"utilities": [["RubickAgent", 1.], ["Other", .3], ["Opponent", .8]]}]   # Mismatch after the first offer

    agent.analyzeHistory()

    assert agent.isHistoryAnalyzed and agent.acceptanceLimits == [.6, 0.]


def test_rubick_saves_the_offers_for_its_profile(preference, tmp_path):
    """The offers of each negotiation are saved for the profile and used in the next negotiation."""
    agent = learning(Rubick, preference, tmp_path)
    offer = agent.act(0.)
    agent.receive_bid(preference.bids[-1], .1)
    agent.terminate(False, "Opponent", 1.)

    files = list(tmp_path.glob("history_*.json"))

    assert len(files) == 1
    assert json.loads(files[0].read_text()) == [{"utilities": [["RubickAgent", offer.bid.utility],
                                                               ["Opponent", preference.bids[-1].utility]]}]

    agent = learning(Rubick, preference, tmp_path)

    assert len(agent.history) == 1

    agent = initiate(Rubick, preference)
    agent.terminate(False, None, 1.)

    assert agent.historyPath is None and agent.history == []

# SAGA

@pytest.fixture
def saga():
    """SAGA agent in the domain "NoNoise_S_OppMed_BalZero_2" with a seeded random generator."""
    return initiate(SAGAAgent, nenv.domain_loader("NoNoise_S_OppMed_BalZero_2")[0], 32)


@pytest.mark.parametrize("time", [0., .02, (1 - math.log(2, 3)) / 2, .25, .5, .6])
def test_saga_early_below_target_offer_is_not_accepted(saga, time):
    """The acceptance probability of an offer below the target is zero and finite in the early phase."""
    saga.rnd = SimpleNamespace(random=lambda: 0.)

    with np.errstate(invalid="raise", over="raise"):
        assert not saga.isAcceptable(time, .9, .2)


@pytest.mark.parametrize("draw", [0., .5, .99])
def test_saga_above_target_acceptance_rule(saga, draw):
    """An offer above the target is accepted with the probability of the original rule."""
    time, target, utility = .2, .8, .95
    probability = ((utility - target) / (1. - target + 1e-10)) ** (3 ** ((.5 - time) * 2))
    saga.rnd = SimpleNamespace(random=lambda: draw)

    assert saga.isAcceptable(time, target, utility) == (draw < probability)


def test_saga_low_opening_utility_produces_valid_offer_without_nan(saga):
    """The worst opening offer of the opponent does not produce an invalid target utility."""
    saga.receive_bid(saga.preference.bids[-1], .02)

    with np.errstate(invalid="raise", over="raise"):
        response = saga.act(.02)

    assert isinstance(response, nenv.Offer) and response.bid in saga.preference.bids
    assert math.isfinite(saga.getTarget(.02))


def test_saga_random_preferences_and_children_are_estimated_preferences(preference):
    """The genetic algorithm generates normalized estimated preferences without changing the real one."""
    algorithm = GeneticAlgorithm(preference, pop_size=2, max_generation=1)
    algorithm.rnd.seed(23)
    parent1 = algorithm.random_preference()
    parent2 = algorithm.random_preference()
    child = algorithm.cross_over(parent1, parent2)

    for result in (parent1, parent2, child):
        assert isinstance(result, EstimatedPreference)
        assert all(math.isfinite(result.get_utility(bid)) for bid in preference.bids)

    for parent in (parent1, parent2):
        assert sum(parent[issue] for issue in parent.issues) == pytest.approx(1.)

    assert preference.bids[0].utility == 1. and preference.bids[-1].utility == 0.


# Yushu

def test_yushu_keeps_the_ten_best_received_bids_in_order(preference):
    """The indices of the best ten received bids are sorted by utility, and the earlier bid wins the ties."""
    agent = initiate(Yushu, preference)
    utilities = [.5, .25, .75, .5, 1., 0., .25, .75, .5, .5, .25, 1., .75]

    for utility in utilities:
        agent.opponentHistory.append(preference.get_bid_at(utility))
        agent.opponentUtis.append(utility)
        agent.updateBelief(utility)

    assert agent.bestTenBids == [4, 11, 2, 7, 12, 0, 3, 8, 9, 1]


def test_yushu_target_utility_follows_the_estimated_rounds(preference):
    """The remaining rounds are estimated from the response times in terms of the normalized time."""
    agent = initiate(Yushu, preference)
    agent.resptimes = [.1] * 5
    agent.opponentHistory, agent.opponentUtis, agent.bestTenBids = [preference.get_bid_at(.5)], [.5], [0]
    agent.topponentBidU = .5

    target = agent.getTargetUtility(.5)

    minimum = .86 * (min(.75, .5) / 3 + .75)  # Five rounds left, and the competitiveness is 0.5

    assert agent.roundleft == pytest.approx(5.)
    assert agent.ACCEPTABLEU == pytest.approx(.92)
    assert target == pytest.approx(1. - (1. - minimum) * .5 ** 1.2)
    assert agent.suggestBid is None

    agent.getTargetUtility(.85)  # Less than 1.6 rounds left

    assert agent.suggestBid == preference.get_bid_at(.5)
