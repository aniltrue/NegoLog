"""Opponent models: estimated preferences, learning from fixed offer histories and the estimation metrics."""
import inspect
import math
import random
from types import SimpleNamespace

import numpy as np
import pytest

import nenv
import opponent_models
from nenv.EstimatedPreference import EstimatedPreference
from nenv.OpponentModel import AbstractOpponentModel
from opponent_models import (ANLFrequencyOpponentModel, BayesianOpponentModel, BuyogOpponentModel,
                             ClassicFrequencyOpponentModel, ConflictBasedOpponentModel, CUHKOpponentModel,
                             ExpectationCOMBOpponentModel, GahboninhoOpponentModel, GeniusWebFrequencyOpponentModel,
                             RegressionCOMBOpponentModel, SmithFrequencyOpponentModel, StepwiseCOMBOpponentModel,
                             WindowedFrequencyOpponentModel)

COMB_MODELS = [StepwiseCOMBOpponentModel, ExpectationCOMBOpponentModel, RegressionCOMBOpponentModel]
# Every concrete built-in opponent model, so a newly added model is tested automatically
MODELS = [model for _, model in inspect.getmembers(opponent_models, inspect.isclass)
          if issubclass(model, AbstractOpponentModel) and not inspect.isabstract(model)]

ISSUES = {"color": {"red": 1., "blue": .2}, "size": {"small": .2, "medium": .6, "large": 1.}}
ISSUE_WEIGHTS = {"color": .7, "size": .3}


@pytest.fixture
def reference(make_preference):
    """Real preference of the opponent with two issues and six bids."""
    return make_preference(ISSUES, ISSUE_WEIGHTS)


@pytest.fixture
def single_value(make_preference):
    """Real preference with a single bid."""
    return make_preference({"only": {"value": 1.}}, {"only": 1.})


def weights_of(preference):
    """Issue weights followed by the value weights."""
    return ([preference[issue] for issue in preference.issues] +
            [preference[issue, value] for issue in preference.issues for value in issue.values])


def assert_normalized(preference, bids, max_normalized=True):
    """The weights are finite and normalized, and the utilities are in [0, 1]."""
    assert all(math.isfinite(weight) and weight >= 0 for weight in weights_of(preference))
    assert sum(preference[issue] for issue in preference.issues) == pytest.approx(1.)

    for issue in preference.issues:
        if max_normalized:
            assert max(preference[issue, value] for value in issue.values) == pytest.approx(1.)
        else:  # COMB, Smith and GeniusWeb report the evaluation values without normalizing by the maximum
            assert max(preference[issue, value] for value in issue.values) <= 1.

    for bid in bids:
        assert 0 <= preference.get_utility(bid) <= 1. + 1e-12


# Estimated Preference

@pytest.mark.parametrize("mode, expected", [
    ("Uniform", [.5, .5, 1., 1., 1., 1., 1.]),
    ("Opposite", [.3, .7, 0., 1., 1., .5, 0.]),  # 1 - weight, then normalized
    ("Same", [.7, .3, 1., .2, .2, .6, 1.]),
])
def test_estimated_preference_initiation_modes(reference, mode, expected):
    """Initiate the estimated preference without changing the real preference."""
    issue_weights, value_weights = reference.issue_weights, reference.value_weights

    assert weights_of(EstimatedPreference(reference, mode)) == pytest.approx(expected)
    assert reference.issue_weights == issue_weights and reference.value_weights == value_weights


def test_unknown_initiation_mode_is_rejected(reference):
    """Reject an unknown initiation mode."""
    with pytest.raises(ValueError):
        EstimatedPreference(reference, "Inverse")


def test_zero_weights_of_a_single_value_are_normalized(single_value):
    """Normalize the zero weights uniformly."""
    estimated = EstimatedPreference(single_value)

    assert_normalized(estimated, single_value.bids)

    estimated["only"] = 0.
    estimated["only", "value"] = 0.
    estimated.normalize()

    assert weights_of(estimated) == [1., 1.]


# Learning

@pytest.mark.parametrize("model_class", [ClassicFrequencyOpponentModel, WindowedFrequencyOpponentModel,
                                         CUHKOpponentModel, SmithFrequencyOpponentModel, ANLFrequencyOpponentModel,
                                         GahboninhoOpponentModel, GeniusWebFrequencyOpponentModel,
                                         BuyogOpponentModel])
def test_frequency_models_start_from_uniform_preference(reference, model_class):
    """Frequency models start from the uniform estimated preference."""
    model = model_class(reference)

    assert type(model.preference) is EstimatedPreference
    assert weights_of(model.preference) == pytest.approx([.5, .5, 1., 1., 1., 1., 1.])


@pytest.mark.parametrize("model_class", MODELS)
@pytest.mark.parametrize("single", [False, True])
def test_models_stay_normalized_for_repeated_offers(reference, single_value, model_class, single):
    """Cross both 25-offer windows with repeated offers, also in a single-bid domain."""
    preference = single_value if single else reference
    model = model_class(preference)
    max_normalized = model_class not in COMB_MODELS + [SmithFrequencyOpponentModel, GeniusWebFrequencyOpponentModel]

    assert_normalized(model.preference, preference.bids, max_normalized)

    for step in range(55):
        model.update(preference.bids[(step // 3) % len(preference.bids)], step / 100)

        assert_normalized(model.preference, preference.bids, max_normalized)


EXPECTED_HISTORY_WEIGHTS = {
    ClassicFrequencyOpponentModel: [0.5454545454545454, 0.45454545454545453, 1.0, 0.75, 1.0, 0.6666666666666666, 1.0],
    WindowedFrequencyOpponentModel: [.5, .5, 1., .8801117367933934, .9306048591020994, .8408964152537145, 1.],
    BayesianOpponentModel: [.4669460396853756, .5330539603146244, 1., .061887360001030484, .5295607121862227,
                            .7647909673065477, 1.],
    ConflictBasedOpponentModel: [0.6, 0.4, 1.0, 0.5, 0.6666666666666666, 0.3333333333333333, 1.0],
    CUHKOpponentModel: [.5, .5, 1., .5, 2 / 3, 1 / 3, 1.],
    SmithFrequencyOpponentModel: [4 / 7, 3 / 7, 4 / 6, 2 / 6, 2 / 6, 1 / 6, 3 / 6],  # Counts / 6 offers
    ANLFrequencyOpponentModel: [4 / 7, 3 / 7, 1., (3 ** (2 / 3) - 1) / (5 ** (2 / 3) - 1),
                                (3 ** .75 - 1) / (4 ** .75 - 1), (2 ** .75 - 1) / (4 ** .75 - 1), 1.],
    GahboninhoOpponentModel: [0.5420947054890279, 0.457905294510972, 1., .4, 2 / 3, 1 / 3, 1.],
    GeniusWebFrequencyOpponentModel: [.5, .5, 4 / 6, 2 / 6, 2 / 6, 1 / 6, 3 / 6],  # Equal issue weights, counts / 6
    BuyogOpponentModel: [0.5636066694226585, 0.4363933305773415, 1., 0.6091549295774648, 0.917098445595855,
                         0.45595854922279794, 1.],
    StepwiseCOMBOpponentModel: [0.4957695966667754, 0.5042304033332247, 0.775387553011617, 0.6018753424391148,
                                0.5849778298594825, 0.47400259950113105, 0.7433827526339326],
    ExpectationCOMBOpponentModel: [0.5035849888314529, 0.49641501116854725, 0.7395685433520306, 0.6256266842968581,
                                   0.596151597191037, 0.5311976681459811, 0.702690043451018],
    RegressionCOMBOpponentModel: [0.5044958131177049, 0.4955041868822951, 0.9151703521308517, 0.4751916867552967,
                                  0.47408330093145895, 0.47919708378335923, 0.8804896319783811],
}


@pytest.mark.parametrize("model_class", MODELS)
def test_fixed_offer_history_has_stable_preference_output(reference, model_class):
    """The estimated preference after a fixed offer history does not change."""
    model = model_class(reference)

    for step, index in enumerate([0, 0, 2, 3, 1, 5]):
        model.update(reference.bids[index], step / 10)

    assert weights_of(model.preference) == pytest.approx(EXPECTED_HISTORY_WEIGHTS[model_class], rel=1e-10, abs=1e-10)


def test_bayesian_predicted_utility_follows_negotiation_time(reference):
    """The predicted utility of the opponent is 1 - 0.9 t, and the repeated offers are ignored."""
    model = BayesianOpponentModel(reference)
    model.update(reference.bids[0], 0.)

    assert model.fPreviousBidUtility == pytest.approx(1.)

    model.update(reference.bids[0], .5)

    assert model.fPreviousBidUtility == pytest.approx(1.)

    for bid in reference.bids[1:]:
        model.update(bid, .99)

        assert model.fPreviousBidUtility == pytest.approx(1. - .9 * .99)


def test_conflict_based_issue_weights_follow_equation_3(make_preference):
    """The middle issue starts with 1 / n, then the weights change by 1 / n of the neighbor."""
    preference = make_preference({"x": {"a": 1.}, "y": {"a": 1.}, "z": {"a": 1.}}, {"x": .2, "y": .3, "z": .5})
    model = ConflictBasedOpponentModel(preference)

    assert [model.preference[issue] for issue in model.issue_ordering] == pytest.approx([2 / 9, 3 / 9, 4 / 9])


def test_cuhk_counts_repeats_while_conflict_model_ignores_identical_comparisons(reference):
    """CUHK counts the repeated offers, Conflict-Based model does not compare identical offers."""
    bid = reference.bids[0]
    cuhk = CUHKOpponentModel(reference)
    conflict = ConflictBasedOpponentModel(reference)

    for step in range(4):
        cuhk.update(bid, step / 10)
        conflict.update(bid, step / 10)

    assert len(cuhk.bid_history) == 1
    assert cuhk.value_counts[reference.issues[0]][bid[reference.issues[0]]] == 4
    assert len(conflict.offer_history) == 4
    assert conflict.comparison_map == []


def test_cuhk_stops_counting_after_100_distinct_bids(make_preference):
    """CUHK stops counting the values after the 101st distinct offer."""
    preference = make_preference({"x": {"v%d" % i: 1. for i in range(11)}, "y": {"v%d" % i: 1. for i in range(10)}},
                                 {"x": .5, "y": .5})
    cuhk = CUHKOpponentModel(preference)

    for bid in preference.bids[:100]:
        cuhk.update(bid, 0.)

    cuhk.update(preference.bids[0], 0.)

    assert sum(cuhk.value_counts[preference.issues[0]].values()) == 101

    cuhk.update(preference.bids[100], 0.)
    cuhk.update(preference.bids[0], 0.)

    assert len(cuhk.bid_history) == 101
    assert sum(cuhk.value_counts[preference.issues[0]].values()) == 101


def test_anl_issue_weights_follow_the_spread_of_the_offered_values(make_preference):
    """A repeated value gives the weight 1, equally spread values give 0, and a never offered value gets 0."""
    preference = make_preference({"x": {"a": 1., "b": 1.}, "y": {"c": 1., "d": 1.}}, {"x": .5, "y": .5})
    model = ANLFrequencyOpponentModel(preference)

    model.update(nenv.Bid({"x": "a", "y": "c"}), 0.)
    model.update(nenv.Bid({"x": "a", "y": "d"}), .1)

    assert weights_of(model.preference) == pytest.approx([1., 0., 1., 0., 1., 1.])


def test_smith_weights_follow_the_most_offered_values(make_preference):
    """The issue weight is the count of the most offered value divided by the number of offers, then normalized."""
    preference = make_preference({"x": {"a": 1., "b": 1.}, "y": {"c": 1., "d": 1.}}, {"x": .5, "y": .5})
    model = SmithFrequencyOpponentModel(preference)

    for y in ["c", "d", "d", "d"]:
        model.update(nenv.Bid({"x": "a", "y": y}), 0.)

    assert weights_of(model.preference) == pytest.approx([4 / 7, 3 / 7, 1., 0., .25, .75])


def test_gahboninho_first_value_bonus_and_inverse_variance_weights(reference):
    """The first value gets the bonus, repeated offers are ignored, and the weights are inverse to the variances."""
    model = GahboninhoOpponentModel(reference)

    for index in [0, 0, 2, 3, 1, 5]:
        model.update(reference.bids[index], 0.)

    color, size = reference.issues

    assert len(model.opponent_bids) == 5
    assert model.get_importance(color, "red") == 3 + 5 // 2 and model.get_importance(size, "large") == 2 + 5 // 3
    assert model.variances[color] == pytest.approx((2 * (5 / 7 / 2) ** 2 + 3 * ((5 / 7 - 1) / 2) ** 2) / 7)

    weights = [1. / 3., model.variances[color] / 3. / model.variances[size]]  # The color has the minimum variance

    assert [model.preference[color], model.preference[size]] == pytest.approx([weight / sum(weights)
                                                                                for weight in weights])


def test_buyog_learns_at_the_beginning_and_nothing_at_the_deadline(reference):
    """At t = 0, the issue weights and the evaluations of the second offer change; at t = 1, nothing changes."""
    early, late = BuyogOpponentModel(reference), BuyogOpponentModel(reference)

    for model, t in [(early, 0.), (late, 1.)]:
        model.update(nenv.Bid({"color": "red", "size": "large"}), t)
        model.update(nenv.Bid({"color": "red", "size": "small"}), t)

    golden_value = .3 / 2  # The color is unchanged
    total = 1 + golden_value

    # As in Genius, all weights are renormalized after each issue: w -= (sum - 1) (w + 0.05) / (sum + 0.05 n)
    color, size = (.5 + golden_value) / total, .5
    diff, corrected = color + size - 1, color + size + .1
    color, size = color - diff * (color + .05) / corrected, size - diff * (size + .05) / corrected
    size /= total
    diff, corrected = color + size - 1, color + size + .1
    color, size = color - diff * (color + .05) / corrected, size - diff * (size + .05) / corrected

    assert weights_of(early.preference) == pytest.approx([color, size, 1., 1 / 101, 1., 1 / 101, 1 / 101])
    assert weights_of(late.preference) == pytest.approx([.5, .5, 1., 1., 1., 1., 1.])


# Estimation metrics

class TableModel(AbstractOpponentModel):
    """Opponent model with fixed estimated utilities, where each bid is encoded as its own column."""

    def __init__(self, estimates):
        self._pref = SimpleNamespace(weight_vector=np.array(estimates))

    @property
    def name(self):
        return "TableModel"

    def update(self, bid, t):
        pass


def table(utilities, order=None):
    """Real preference with the given utilities, where each bid is encoded as its own column."""
    order = list(range(len(utilities))) if order is None else list(order)

    return SimpleNamespace(vectorized_bids=np.eye(len(utilities))[order], weight_vector=np.array(utilities))


def test_calculate_error_matches_the_utilities_of_a_real_model():
    """RMSE of the vectorized calculation equals the RMSE of the utilities."""
    pref_a, pref_b = nenv.domain_loader("M_OppMed_BalZero_1")
    model = ClassicFrequencyOpponentModel(pref_a)

    for t, bid in enumerate(pref_b.bids[:30]):
        model.update(bid, t / 30)

    rmse = model.calculate_error(pref_b)[0]
    expected = np.sqrt(np.mean([(bid.utility - model.preference.get_utility(bid)) ** 2 for bid in pref_b.bids]))

    assert rmse == pytest.approx(expected)


@pytest.mark.parametrize("order", [(0, 1, 2, 3), (0, 1, 3, 2), (2, 0, 3, 1)])
def test_correlations_follow_utilities_not_bid_identifiers(order):
    """The metrics do not depend on the order of the bids."""
    rmse, spearman, kendall, _, _ = TableModel([.8, .4, 1., .6]).calculate_error(table([1., .8, .6, .4], order))

    assert rmse == pytest.approx(math.sqrt(.1))
    assert spearman == pytest.approx(0.) and kendall == pytest.approx(0.)


@pytest.mark.parametrize("estimated, expected", [([1., .5, 0.], 1.), ([0., .5, 1.], -1.),
                                                 ([1., 1., 0.], (math.sqrt(3) / 2, math.sqrt(2 / 3)))])
def test_rank_correlations_of_perfect_reversed_and_tied_estimations(estimated, expected):
    """Tied utilities use tied ranks."""
    spearman, kendall = expected if isinstance(expected, tuple) else (expected, expected)

    _, actual_spearman, actual_kendall, _, _ = TableModel(estimated).calculate_error(table([1., .5, 0.]))

    assert actual_spearman == pytest.approx(spearman) and actual_kendall == pytest.approx(kendall)


@pytest.mark.parametrize("real, estimated", [([1., .5, 0.], [1., 1., 1.]), ([1., 1., 1.], [1., .5, 0.]), ([1.], [1.])])
def test_undefined_correlations_are_zero(real, estimated):
    """The correlations of constant utilities or a single bid are zero."""
    rmse, spearman, kendall, pearson, _ = TableModel(estimated).calculate_error(table(real))

    assert math.isfinite(rmse)
    assert spearman == kendall == pearson == 0.


def test_pearson_measures_linear_correlation():
    """Pearson is one only for the linear relation, while Spearman is one for the same ranking."""
    assert TableModel([.9, .5, .1]).calculate_error(table([1., .5, 0.]))[3] == pytest.approx(1.)

    _, spearman, _, pearson, _ = TableModel([1., .2, 0.]).calculate_error(table([1., .5, 0.]))

    assert spearman == pytest.approx(1.) and pearson < 1.


@pytest.mark.parametrize("real, estimated, expected", [
    ([1., .5], [1., .5], 0.),                   # Perfect estimation
    ([1., .5], [.5, 1.], 100. * 2 * .5 / .75 / 2),
    ([0., 1.], [0., 1.], 0.),                   # Both zero is not an error
    ([0., 1.], [.5, 1.], 100.),                 # Zero real utility is still defined
])
def test_smape(real, estimated, expected):
    """SMAPE in terms of percentage."""
    assert TableModel(estimated).calculate_error(table(real))[4] == pytest.approx(expected)


def test_disabled_metrics_are_not_calculated_and_rng_is_not_used():
    """Disabled metrics are None, and the calculation does not consume the random generator."""
    before = random.getstate()

    assert TableModel([.2, .8]).calculate_error(table([1., 0.]), False, False, False, False, False) == (None,) * 5

    TableModel([.2, .8]).calculate_error(table([1., 0.]))

    assert random.getstate() == before
