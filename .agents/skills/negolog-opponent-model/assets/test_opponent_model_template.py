"""Tests of an opponent model: copy to tests/test_<model>.py, replace the import below and add behaviour tests.

The first tests apply to every model: a valid estimate before any offer, after many and repeated offers and in a
single-bid domain, and in a real session as a configured estimator. ``make_preference`` and the seeding come from
tests/conftest.py. A new *built-in* model is collected by tests/test_opponent_models.py automatically, and it also
needs an entry in ``EXPECTED_HISTORY_WEIGHTS`` there.
"""
import math

import pytest

from agents import BoulwareAgent, ConcederAgent
from nenv import SessionManager

from my_models.my_model import MyModel  # TODO: your opponent model

ISSUES = {"color": {"red": 1., "blue": .2}, "size": {"small": .2, "medium": .6, "large": 1.}}
ISSUE_WEIGHTS = {"color": .7, "size": .3}
MAX_NORMALIZED = True   #: Whether the best value of each issue has evaluation 1 (False for e.g. COMB-like models)


@pytest.fixture
def reference(make_preference):
    """Real preference of the opponent: two issues, six bids."""
    return make_preference(ISSUES, ISSUE_WEIGHTS)


@pytest.fixture
def single_bid(make_preference):
    """Real preference with a single bid."""
    return make_preference({"only": {"value": 1.}}, {"only": 1.})


def bid_of(preference, **values):
    """The bid of the domain with the given values, e.g. ``bid_of(reference, color="red", size="large")``."""
    return next(bid for bid in preference.bids if all(bid[issue] == values[issue.name] for issue in preference.issues))


def assert_valid(estimated, bids):
    """Finite, non-negative weights; issue weights sum to 1; values normalized; utilities in [0, 1]."""
    assert sum(estimated[issue] for issue in estimated.issues) == pytest.approx(1.)

    for issue in estimated.issues:
        values = [estimated[issue, value] for value in issue.values]

        assert all(math.isfinite(weight) and weight >= 0 for weight in values + [estimated[issue]])
        assert max(values) == pytest.approx(1.) if MAX_NORMALIZED else max(values) <= 1. + 1e-12

    for bid in bids:
        assert 0. <= estimated.get_utility(bid) <= 1. + 1e-12


def test_estimate_is_valid_before_any_offer(reference):
    """The estimate is used before the first offer arrives (uniform start)."""
    assert_valid(MyModel(reference).preference, reference.bids)


@pytest.mark.parametrize("single", [False, True], ids=["six_bids", "single_bid"])
def test_estimate_stays_valid_after_many_and_repeated_offers(reference, single_bid, single):
    """Repeated offers (no new information) and a single-bid domain must not break the normalization."""
    preference = single_bid if single else reference
    model = MyModel(preference)

    for step in range(60):
        model.update(preference.bids[(step // 3) % len(preference.bids)], step / 60)

        assert_valid(model.preference, preference.bids)


def test_most_offered_values_are_estimated_as_the_best(reference):
    """Frequency assumption: the opponent offers its preferred values most (adapt it if your model assumes otherwise)."""
    model = MyModel(reference)

    for t, values in enumerate([("red", "large"), ("red", "large"), ("red", "large"), ("red", "medium"),
                                ("blue", "large")]):
        model.update(bid_of(reference, color=values[0], size=values[1]), t / 10)

    estimated = model.preference
    color, size = estimated.issues

    assert estimated[color, "red"] > estimated[color, "blue"]
    assert estimated[size, "large"] > max(estimated[size, "medium"], estimated[size, "small"])


def test_works_as_an_estimator_in_a_real_session(tmp_path):
    """Configured as an estimator: updated on every received offer, with finite metrics against the real preference."""
    manager = SessionManager(BoulwareAgent, ConcederAgent, "NoNoise_S_OppMed_BalZero_2", None, 30, [MyModel], [])
    manager.run(str(tmp_path / "session.csv"))

    for estimator, real in [(manager.agentA.estimators[0], manager.prefB), (manager.agentB.estimators[0], manager.prefA)]:
        assert all(math.isfinite(metric) for metric in estimator.calculate_error(real))


# TODO: a fixed offer history with expected weights derived by hand (or from the paper / original code) - never by
# running the model and copying its output. Example for the template frequency model (issue gain 0.1):
#
# def test_fixed_offer_history(reference):
#     model = MyModel(reference)
#     for t, values in enumerate([("red", "large"), ("red", "large"), ("red", "medium")]):
#         model.update(bid_of(reference, color=values[0], size=values[1]), t / 10)
#     estimated = model.preference
#     color, size = estimated.issues
#     # Round 2: both issues unchanged (+0.1 each, still equal); round 3: only color unchanged -> 0.6 / 1.1
#     assert estimated[color] == pytest.approx(.6 / 1.1)
#     assert estimated[size] == pytest.approx(.5 / 1.1)
#     # Value counts divided by the maximum count under the issue
#     assert [estimated[color, v] for v in ("red", "blue")] == pytest.approx([1., 0.])
#     assert [estimated[size, v] for v in ("small", "medium", "large")] == pytest.approx([0., .5, 1.])
