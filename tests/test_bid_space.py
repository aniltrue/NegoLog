"""Bids, vectorized preferences and the bid space (Pareto, Nash, Kalai and the domain metrics)."""

import itertools

import numpy as np
import pytest

import nenv
from nenv import Bid, EditablePreference, Issue
from nenv.BidSpace import BidPoint, BidSpace
from nenv.EstimatedPreference import EstimatedPreference


def test_equal_bid_contents_have_equal_hashes_in_any_issue_order():
    """Bids are equal by their contents, independently of the issue order and the utility."""
    issue = Issue("color", ["red", "blue"])
    left = Bid({issue: "red", "size": "large"}, .8)
    right = Bid({"size": "large", "color": "red"}, .2)

    assert left == right and hash(left) == hash(right)
    assert {left: "observed"}[right] == "observed"

    partial = Bid({"color": "red"})  # Different or incomplete contents are unequal, without a KeyError

    assert not (left == partial or partial == left)
    assert not (left == {} or left == {"color": "red"})
    assert left == .8  # Comparison with the utility


def test_bids_are_ordered_by_their_utilities():
    """Bids are compared with another bid or a utility value via their utilities."""
    low, high = Bid({"color": "blue"}, .2), Bid({"color": "red"}, .8)

    assert high > low and high >= low and low < high and low <= high
    assert high > .5 and high >= .8 and low < .5 and low <= .2
    assert not (low > high or low >= high or high < low or high <= low)
    assert sorted([high, low]) == [low, high]


def test_actions_are_equal_by_their_type_and_bid():
    """An offer and an acceptance of the same bid are different actions."""
    bid = Bid({"color": "red"}, .8)

    assert nenv.Offer(bid) == nenv.Offer(bid.copy()) and nenv.Accept(bid) == nenv.Accept(bid.copy())
    assert nenv.Offer(bid) != nenv.Accept(bid) and len({nenv.Offer(bid), nenv.Accept(bid)}) == 2
    assert str(nenv.Offer(bid)) == repr(nenv.Offer(bid)) == "Offer: " + str(bid)
    assert str(nenv.Accept(bid)) == repr(nenv.Accept(bid)) == "Accept: " + str(bid)


# Vectorization

@pytest.mark.parametrize("domain_name", ["NoNoise_S_OppMed_BalZero_2", "M_OppMed_BalZero_1"])
def test_vectorized_utilities_match_get_utility(domain_name):
    """Vectorized bids multiplied by the weight vector of any profile of the domain give the utilities."""
    pref_a, pref_b = nenv.domain_loader(domain_name)

    assert pref_a.columns == pref_b.columns
    assert pref_a.vectorized_bids is pref_a.vectorized_bids  # Generated once
    assert pref_a.vectorized_bids.shape == (len(pref_a.bids), len(pref_a.columns))
    assert np.all(pref_a.vectorized_bids.sum(axis=1) == len(pref_a.issues))

    for owner, other in [(pref_a, pref_a), (pref_a, pref_b), (pref_b, pref_a)]:
        np.testing.assert_allclose(owner.vectorized_bids @ other.weight_vector,
                                   [other.get_utility(bid) for bid in owner.bids])


def test_estimated_weight_vector_follows_weight_changes():
    """The weight vector of a mutable preference follows the changes of the weights."""
    pref, _ = nenv.domain_loader("NoNoise_S_OppMed_BalZero_2")
    estimated = EstimatedPreference(pref)
    issue = estimated.issues[0]
    value = issue.values[0]
    estimated[issue, value] = 0.

    assert estimated.weight_vector[pref.columns.index((issue, value))] == 0.

    np.testing.assert_allclose(pref.vectorized_bids @ estimated.weight_vector,
                               [estimated.get_utility(bid) for bid in pref.bids])


# Bid Space

def test_bid_points_are_ordered_by_the_product_score():
    """Bid points are compared by their Nash product, and they are equal to their bids."""
    bid = Bid({"issue": "a"})
    low, high = BidPoint(bid, .5, .5), BidPoint(Bid({"issue": "b"}), .9, .9)

    assert high > low and high >= low and low < high and low <= high
    assert low == BidPoint(bid.copy(), .1, .1) and low == bid and low != high
    assert hash(low) == hash(bid) and str(low) == str(bid) and repr(low) == repr(bid)


@pytest.mark.parametrize("first_access", [len, list])
def test_lazy_bid_space_generates_all_points_on_first_access(first_access):
    """Generate the complete bid space on either the first length or iteration access."""
    pref = EditablePreference({"issue": 1.}, {"issue": {"a": 1., "b": .5, "c": .1}})
    space = BidSpace(pref, pref)

    first_access(space)

    assert len(space) == 3
    assert [point.bid for point in space] == pref.bids


def test_kalai_point_tie_is_broken_by_the_distance_to_ideal_point():
    """Among the Pareto bid points with the same lowest asymmetry, Kalai is the closest one to (1, 1)."""
    pref_a = EditablePreference({"issue": 1.}, {"issue": {"a": 1., "b": .25, "c": .625, "d": 0.}})
    pref_b = EditablePreference({"issue": 1.}, {"issue": {"a": 0., "b": .5, "c": .375, "d": 1.}})
    space = BidSpace(pref_a, pref_b)

    assert [(p.utility_a, p.utility_b) for p in space.pareto] == [(0., 1.), (.25, .5), (.625, .375), (1., 0.)]
    assert (space.kalai_point.utility_a, space.kalai_point.utility_b) == (.625, .375)


def test_symmetric_nash_and_kalai_ties_choose_the_higher_utility_of_agent_a():
    """Nash and Kalai prefer the higher utility of AgentA when the tied bid points are equally close to (1, 1)."""
    pref_a = EditablePreference({"issue": 1.}, {"issue": {"a": .5, "b": .75, "c": 0.}})
    pref_b = EditablePreference({"issue": 1.}, {"issue": {"a": .75, "b": .5, "c": 0.}})
    space = BidSpace(pref_a, pref_b)

    assert (space.nash_point.utility_a, space.nash_point.utility_b) == (.75, .5)
    assert (space.kalai_point.utility_a, space.kalai_point.utility_b) == (.75, .5)


@pytest.mark.parametrize("utilities_a, utilities_b, expected", [
    ([.1 + .2, .3, 1.], [.5, .6, 0.], ["y", "z"]),  # AgentA: 0.30000000000000004 == 0.3
    ([.3, .2, 1.], [.1 + .7, .8, 0.], ["x", "z"]),  # AgentB: 0.7999999999999999 == 0.8
])
def test_pareto_ignores_floating_point_errors_of_equal_utilities(utilities_a, utilities_b, expected):
    """Utilities that differ only by a floating-point error are equal, so a dominated bid point is not on Pareto."""
    pref_a = EditablePreference({"issue": 1.}, {"issue": dict(zip("xyz", utilities_a))})
    pref_b = EditablePreference({"issue": 1.}, {"issue": dict(zip("xyz", utilities_b))})

    assert [point.bid["issue"] for point in BidSpace(pref_a, pref_b).pareto] == expected


def test_nash_point_tie_is_broken_by_the_distance_to_ideal_point():
    """Among the bid points with the same highest Nash product, Nash is the closest one to (1, 1)."""
    pref_a = EditablePreference({"issue": 1.}, {"issue": {"a": .25, "b": .5, "c": 0.}})
    pref_b = EditablePreference({"issue": 1.}, {"issue": {"a": 1., "b": .5, "c": 0.}})
    space = BidSpace(pref_a, pref_b)

    assert (space.nash_point.utility_a, space.nash_point.utility_b) == (.5, .5)  # Not the first one, (0.25, 1)


def single_issue_space(utilities_a, utilities_b) -> BidSpace:
    """A bid space of one issue whose values have the given utilities for both agents."""
    values = ["v%d" % i for i in range(len(utilities_a))]

    return BidSpace(EditablePreference({"issue": 1.}, {"issue": dict(zip(values, utilities_a))}),
                    EditablePreference({"issue": 1.}, {"issue": dict(zip(values, utilities_b))}))


def test_conflict_level_matches_negmas_examples():
    """Zero-sum preferences have conflict level 1 and the same preferences 0, as in the examples of NegMAS."""
    utilities = np.random.default_rng(0).random(10)

    assert single_issue_space(utilities, 1. - utilities).calculate_conflict_level() == 1.
    assert single_issue_space(utilities, utilities).calculate_conflict_level() == 0.
    assert single_issue_space(np.linspace(0, 1, 10), np.linspace(1, 0, 10)).calculate_conflict_level() == 1.
    assert single_issue_space([.5, .5], [.5, .5]).calculate_conflict_level() == 1.  # No comparable pair


@pytest.mark.parametrize("seed", range(20))
def test_conflict_level_and_balance_values_match_their_definitions(seed):
    """Conflict level (NegMAS) and balance values (MiCRO) match a brute-force count over all bid pairs and rounds,
    including the tied utilities."""
    rng = np.random.default_rng(seed)
    n = int(rng.integers(2, 30))
    a, b = np.round(rng.random(n), 1), np.round(rng.random(n), 1)  # Many ties
    space = single_issue_space(a, b)

    conflicts = [(a[i] - a[j]) * (b[i] - b[j]) < 0 for i, j in itertools.combinations(range(n), 2)
                 if a[i] != a[j] or b[i] != b[j]]

    assert space.calculate_conflict_level() == pytest.approx(np.mean(conflicts) if conflicts else 1.)

    x, y = np.sort(a)[::-1], np.sort(b)[::-1]   # The i-th highest utilities
    balance_set = next(s for s in ((a >= x[i]) & (b >= y[i]) for i in range(n)) if s.any())

    assert space.calculate_balance_values() == (a[balance_set].min(), b[balance_set].min())


def test_balance_values_of_a_symmetric_domain_are_the_nash_point():
    """If a Pareto-optimal bid has the same rank for both agents, its utilities are the balance values (Proposition 3
    of de Jonge, 2022); so the similarity score of a symmetric domain is 0."""
    space = single_issue_space([1., .8, .6, .3, 0.], [0., .3, .6, .8, 1.])

    assert space.calculate_balance_values() == (.6, .6)
    assert (space.nash_point.utility_a, space.nash_point.utility_b) == (.6, .6)
    assert space.calculate_balance_similarity() == 0.

    space = single_issue_space([1., .9, .2, 0.], [0., .5, .6, 1.])  # Balance set {.9/.5, .2/.6} -> (.2, .5)

    assert space.calculate_balance_values() == (.2, .5)
    assert space.calculate_balance_similarity() == pytest.approx(max(abs(space.nash_point.utility_a - .2),
                                                                    abs(space.nash_point.utility_b - .5)))


@pytest.mark.parametrize("domain_name", ["NoNoise_S_OppMed_BalZero_2", "M_OppMed_BalZero_1"])
@pytest.mark.parametrize("estimated", [False, True])  # Uniform estimation creates many ties
def test_bid_space_points_and_metrics_match_their_definitions(domain_name, estimated):
    """Pareto, Nash, Kalai, opposition and balance score match their definitions."""
    pref_a, pref_b = nenv.domain_loader(domain_name)
    space = BidSpace(pref_a, EstimatedPreference(pref_a) if estimated else pref_b)
    points = space.bid_points
    utilities_a, utilities_b = np.array([p.utility_a for p in points]), np.array([p.utility_b for p in points])
    dominated = [np.any((utilities_a >= p.utility_a) & (utilities_b >= p.utility_b) &
                        ((utilities_a > p.utility_a) | (utilities_b > p.utility_b))) for p in points]
    pareto = sorted([p for p, is_dominated in zip(points, dominated) if not is_dominated],
                    key=lambda p: (p.utility_a, p.utility_b))

    assert [p.bid for p in space.pareto] == [p.bid for p in pareto]

    best_product = max(p.product_score for p in points)
    nash_candidates = [p for p in points if p.product_score == best_product]

    assert min(nash_candidates, key=lambda p: (p - BidPoint(None, 1., 1.), -p.utility_a)).bid == space.nash_point.bid
    assert any(space.kalai_point.bid == p.bid for p in pareto)
    asymmetry = min(abs(p.utility_a - p.utility_b) for p in pareto)
    assert abs(space.kalai_point.utility_a - space.kalai_point.utility_b) == asymmetry
    assert min((p for p in pareto if abs(p.utility_a - p.utility_b) == asymmetry),
               key=lambda p: (p - BidPoint(None, 1., 1.), -p.utility_a)).bid == space.kalai_point.bid
    assert space.calculate_opposition() == pytest.approx(space.kalai_point - BidPoint(None, 1., 1.))
    assert space.calculate_balance_score() == pytest.approx(
        np.mean(np.sort([p.utility_a for p in points]) - np.sort([p.utility_b for p in points])))


def test_reservation_value_is_the_utility_of_the_reservation_bid(make_preference):
    """The reservation value is the utility of the reservation bid, or 0 without a reservation bid."""
    issues, weights = {"a": {"x": 1., "y": .5}, "b": {"x": .2, "y": 1.}}, {"a": .6, "b": .4}

    assert make_preference(issues, weights).reservation_bid is None
    assert make_preference(issues, weights).reservation_value == 0.

    pref = make_preference(issues, weights, {"a": "y", "b": "x"})

    assert pref.reservation_bid == {"a": "y", "b": "x"}
    assert pref.reservation_value == pytest.approx(.6 * .5 + .4 * .2) == pref.reservation_bid.utility

    # An editable preference follows the weight changes, and the reservation bid can be removed
    editable = EditablePreference(weights, issues, {"a": "y", "b": "x"})
    editable["a", "y"] = 1.

    assert editable.reservation_value == pytest.approx(.6 + .4 * .2) == editable.reservation_bid.utility

    editable.set_reservation_bid(None)

    assert editable.reservation_bid is None and editable.reservation_value == 0.

    # It must consist of a value of each issue
    for invalid in [{"a": "y"}, {"a": "y", "b": "z"}, {"a": "y", "b": "x", "c": "x"}]:
        with pytest.raises(ValueError):
            make_preference(issues, weights, invalid)


@pytest.mark.parametrize("domain_name", ["NoNoise_S_OppMed_BalZero_2", "M_OppMed_BalZero_1"])
@pytest.mark.parametrize("target", [(1., 1.), (.8, .6), (.5, .5), (0., 0.), (None, .7), (.3, None)])
def test_common_bid_is_the_closest_bid_point_to_the_target_utilities(domain_name, target):
    """The common bid has the lowest Euclidean distance to the target utilities of both agents."""
    pref_a, pref_b = nenv.domain_loader(domain_name)
    space = BidSpace(pref_a, pref_b)
    common = space.get_common_bid(*target)

    def distance(point: BidPoint) -> float:  # A target utility which is None is ignored
        return sum((utility - goal) ** 2 for utility, goal in zip([point.utility_a, point.utility_b], target)
                   if goal is not None)

    assert common.utility_a == pytest.approx(pref_a.get_utility(common.bid))
    assert common.utility_b == pytest.approx(pref_b.get_utility(common.bid))
    assert distance(common) == pytest.approx(min(distance(p) for p in space.bid_points))

    with pytest.raises(ValueError):
        space.get_common_bid(None, None)


@pytest.mark.parametrize("estimated", [False, True])
def test_copy_has_independent_weights_and_shared_bids(estimated):
    """A copy of an editable (or estimated) preference keeps its class and bids, but its weights are independent."""
    pref = EditablePreference({"a": 1., "b": 1.}, {"a": {"x": 1., "y": .5}, "b": {"x": .2, "y": 1.}})

    if estimated:
        pref = EstimatedPreference(pref, "Same")

    vectorized_bids = pref.vectorized_bids
    other = pref.copy()

    assert type(other) is type(pref)
    assert other.vectorized_bids is vectorized_bids and other.bids == pref.bids
    assert np.allclose(other.weight_vector, pref.weight_vector)

    other["a"] = .9
    other["b", "x"] = .7

    assert pref["a"] == .5 and pref["b", "x"] == .2
    assert not np.allclose(other.weight_vector, pref.weight_vector)

    # The weights are copied without normalization, and the other attributes are kept
    pref["a"] = 3.
    pref.set_reservation_bid({"a": "y", "b": "x"})
    pref.profile_json_path = "profile.json"
    copied = pref.copy()

    assert type(copied) is type(pref) and copied["a"] == 3.
    assert copied.reservation_bid == {"a": "y", "b": "x"} and copied.profile_json_path == "profile.json"
    assert copied.reservation_value == pytest.approx(pref.reservation_value)
    assert copied.issues == pref.issues
