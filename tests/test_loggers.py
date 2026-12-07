"""Loggers: the callbacks, the metrics of the estimators and reading the session logs."""
import copy
import importlib
import inspect
import math
import warnings
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from agents import BoulwareAgent, ConcederAgent
from nenv import Bid, EditablePreference, SessionManager
from nenv.BidSpace import BidSpace
from nenv.OpponentModel import AbstractOpponentModel
from nenv.SessionReplay import SessionReplay
from nenv.logger import (AbstractLogger, DomainCorrelationLogger, EstimatedBidSpaceLogger, EstimatedMoveLogger,
                         EstimatedParetoLogger, EstimatorDomainCorrelationLogger, EstimatorMetricLogger,
                         EstimatorStatisticalTestLogger, StatisticalTestLogger)
from nenv.utils import Move
from nenv.utils.LogTable import LogTable
import opponent_models

METRIC_COLUMNS = {"AgentAEstimatedRMSE", "AgentBEstimatedRMSE", "AgentAEstimatedSpearman", "AgentBEstimatedSpearman",
                  "AgentAEstimatedKendallTau", "AgentBEstimatedKendallTau", "AgentAEstimatedPearson",
                  "AgentBEstimatedPearson", "RMSE", "Spearman", "KendallTau", "Pearson"}
COMBINED_COLUMNS = {"RMSE", "Spearman", "KendallTau", "Pearson"}


class CountingModel(AbstractOpponentModel):
    """Opponent model with fixed metrics, which counts the measurement and update calls."""

    def __init__(self, preference, values):
        super().__init__(preference)

        self.values = values
        self.measurements = 0
        self.updates = 0

    @property
    def name(self):
        return "Model"

    def update(self, bid, time):
        self.updates += 1

    def calculate_error(self, reference, return_rmse=True, return_spearman=True, return_kendall_tau=True,
                        return_pearson=True, return_smape=True):
        self.measurements += 1

        return tuple(self.values) + (None,)


@pytest.fixture
def session(make_preference):
    """Session of two agents, each with a counting opponent model."""
    parties = []

    for name, values in [("A", (.1, .2, .3, .7)), ("B", (.4, .5, .6, .8))]:
        preference = make_preference({"color": {"red": 1., "blue": .2}, "size": {"small": .4, "large": 1.}},
                                     {"color": .7, "size": .3})
        parties.append(SimpleNamespace(name=name, preference=preference, last_received_bids=[],
                                       estimators=[CountingModel(preference, values)]))

    return SimpleNamespace(agentA=parties[0], agentB=parties[1], round=0)


def tournament(round_number, **row):
    """Tournament log of a single session between A and B."""
    result = LogTable(["TournamentResults"])
    result.append({"TournamentResults": {"AgentA": "A", "AgentB": "B", "DomainName": "1", "Round": round_number,
                                         **row}})

    return result


def metrics(value):
    """Session log row of the estimator metrics."""
    return {"AgentAEstimatedRMSE": value, "AgentBEstimatedRMSE": value + 1,
            "AgentAEstimatedSpearman": value + 2, "AgentBEstimatedSpearman": value + 3,
            "AgentAEstimatedKendallTau": value + 4, "AgentBEstimatedKendallTau": value + 5,
            "AgentAEstimatedPearson": value + 6, "AgentBEstimatedPearson": value + 7}


def test_session_path_is_found_from_the_recorded_file_name(tmp_path):
    """Find the session log via the recorded file name even if the results are copied, or via the legacy name."""
    logger = AbstractLogger(str(tmp_path))
    (tmp_path / "sessions").mkdir()
    local = tmp_path / "sessions/a_b_Domaincustom_repeat2.xlsx"
    local.touch()
    row = {"AgentA": "a", "AgentB": "b", "DomainName": "custom",
           "FilePath": r"C:\old\results\sessions\a_b_Domaincustom_repeat2.xlsx"}

    assert Path(logger.get_session_path(row)) == local

    original = tmp_path / "original.xlsx"  # The recorded file is used if the results are not copied
    original.touch()

    assert logger.get_session_path(dict(row, FilePath=str(original))) == str(original)
    assert logger.load_session_data(row) is None  # Nothing is saved for the session

    row.pop("FilePath")

    assert logger.get_session_path(row).endswith("a_b_Domaincustom.csv")

    row["DomainName"] = 2.

    assert logger.get_session_path(row).endswith("a_b_Domain2.csv")

    logger.log_format = "Excel"  # The legacy file name follows the log format

    assert logger.get_session_path(row).endswith("a_b_Domain2.xlsx")


# Estimator Metric Logger

def test_estimator_loggers_work_with_every_opponent_model_in_a_real_session(tmp_path):
    """Log finite metrics of each opponent model for each offer, and read them back for the tournament."""
    (tmp_path / "sessions").mkdir()
    logger = EstimatorMetricLogger(str(tmp_path))
    models = [model for _, model in inspect.getmembers(opponent_models, inspect.isclass)
              if issubclass(model, AbstractOpponentModel) and not inspect.isabstract(model)]
    manager = SessionManager(BoulwareAgent, ConcederAgent, "NoNoise_S_OppMed_BalZero_2", None, 6, models,
                             [logger, EstimatedParetoLogger(str(tmp_path))])
    path = tmp_path / "sessions/Boulware_Conceder_DomainNoNoise_S_OppMed_BalZero_2.csv"
    result = manager.run(str(path))["TournamentResults"]
    names = [model.name for model in manager.agentA.estimators]

    rmse = logger.get_estimator_results(tournament(result["Round"], FilePath=str(path)), names)[0]

    for name in names:
        values = [value for round_values in rmse[name] for value in round_values]

        assert len(values) == 2 * result["NumOffer"]
        assert all(np.isfinite(values))


def test_session_rows_keep_both_agents_and_final_rows_are_combined(session, tmp_path):
    """Offer rows contain the metrics of both agents, the final rows contain only the combined metrics."""
    logger = EstimatorMetricLogger(str(tmp_path))
    bid = session.agentA.preference.bids[0]

    for row in [logger.on_offer("A", bid, .1, session)["Model"], logger.on_offer("B", bid, .2, session)["Model"]]:
        assert set(row) == METRIC_COLUMNS
        assert (row["AgentAEstimatedRMSE"], row["AgentAEstimatedSpearman"], row["AgentAEstimatedKendallTau"]) == \
               (.1, .2, .3)
        assert (row["AgentBEstimatedRMSE"], row["AgentBEstimatedSpearman"], row["AgentBEstimatedKendallTau"]) == \
               (.4, .5, .6)
        assert row["RMSE"] == pytest.approx(.25)

    for row in [logger.on_agreement("B", bid, .3, session)["Model"], logger.on_failure(.4, session)["Model"]]:
        assert set(row) == COMBINED_COLUMNS
        assert row["RMSE"] == pytest.approx(.25)

    assert session.agentA.estimators[0].measurements == session.agentB.estimators[0].measurements == 4


def test_reader_keeps_model_rounds_distinct_and_excludes_acceptance(tmp_path):
    """Read the metrics of each model for each round, without the acceptance row."""
    (tmp_path / "sessions").mkdir()
    log = LogTable(["Session", "First", "Second", "Empty"])

    for index, (round_number, action) in enumerate([(0, "Offer"), (0, "Offer"), (1, "Offer"), (1, "Offer"),
                                                    (2, "Accept")]):
        log.append({"Session": {"Round": round_number, "Action": action},
                    "First": metrics(99. if action == "Accept" else index * 10.),
                    "Second": metrics(99. if action == "Accept" else 100. + index * 10.)})

    log.save(str(tmp_path / "sessions/A_B_Domain1.csv"), "CSV")

    rmse, spearman, kendall, pearson = EstimatorMetricLogger(str(tmp_path)).get_estimator_results(
        tournament(2), ["First", "Second", "Empty"])

    assert rmse == {"First": [[0., 1., 10., 11.], [20., 21., 30., 31.], []],
                    "Second": [[100., 101., 110., 111.], [120., 121., 130., 131.], []],
                    "Empty": [[], [], []]}
    assert spearman["First"] == [[2., 3., 12., 13.], [22., 23., 32., 33.], []]
    assert kendall["Second"] == [[104., 105., 114., 115.], [124., 125., 134., 135.], []]
    assert pearson["First"] == [[6., 7., 16., 17.], [26., 27., 36., 37.], []]


def test_undefined_rank_values_remain_measurements(session, tmp_path):
    """Undefined correlations are read as NaN measurements."""
    (tmp_path / "sessions").mkdir()
    session.agentA.estimators[0].values = (.2, math.nan, math.nan, math.nan)
    session.agentB.estimators[0].values = (.4, math.nan, math.nan, math.nan)
    logger = EstimatorMetricLogger(str(tmp_path))
    log = LogTable(["Session", "Model"])
    log.append({"Session": {"Round": 0, "Action": "Offer"}})
    log.update(logger.on_offer("A", session.agentA.preference.bids[0], 0., session))
    log.save(str(tmp_path / "sessions/A_B_Domain1.csv"), "CSV")

    rmse, spearman, kendall, pearson = logger.get_estimator_results(tournament(0), ["Model"])

    assert rmse["Model"][0] == [.2, .4]
    assert all(math.isnan(value) for value in spearman["Model"][0] + kendall["Model"][0] + pearson["Model"][0])


def test_empty_acceptance_row_is_trimmed(tmp_path):
    """The acceptance row without any metric is not read."""
    (tmp_path / "sessions").mkdir()
    log = LogTable(["Session", "Model"])
    log.append({"Session": {"Round": 0, "Action": "Offer"}, "Model": metrics(.1)})
    log.append({"Session": {"Round": 1, "Action": "Accept"}})
    log.save(str(tmp_path / "sessions/A_B_Domain1.csv"), "CSV")

    rmse = EstimatorMetricLogger(str(tmp_path)).get_estimator_results(tournament(1), ["Model"])[0]

    assert rmse["Model"] == [[.1, 1.1], []]


def test_median_plots_receive_truncated_means_without_mutating_inputs(tmp_path, monkeypatch):
    """Draw the mean of each round, and the rounds until the median round."""
    plots = {}
    monkeypatch.setattr(importlib.import_module("nenv.logger.EstimatorMetricLogger"), "draw_line",
                        lambda data, path, *args: plots.update({path: copy.deepcopy(data)}))
    logger = EstimatorMetricLogger(str(tmp_path))
    rmse = {"First": [[1., 3.], [2., 4.], [6., 8.], [10., 12.]]}
    spearman = {"First": [[.1], [.2], [.3], [.4]]}
    kendall = {"First": [[.5], [.6], [.7], [.8]]}
    pearson = {"First": [[.9], [.8], [.7], [.6]]}
    original = copy.deepcopy((rmse, spearman, kendall, pearson))

    logger.draw(rmse, spearman, kendall, pearson)

    assert (rmse, spearman, kendall, pearson) == original
    assert plots[logger.get_path("opponent model/estimator_rmse")]["First"] == [2., 3., 7., 11.]
    assert plots[logger.get_path("opponent model/estimator_rmse_until_median_round")]["First"] == [2., 3.]
    assert plots[logger.get_path("opponent model/estimator_spearman_until_median_round")]["First"] == [.1, .2]
    assert plots[logger.get_path("opponent model/estimator_kendall_tau_until_median_round")]["First"] == [.5, .6]
    assert plots[logger.get_path("opponent model/estimator_pearson_until_median_round")]["First"] == [.9, .8]


def test_mean_and_median_of_empty_rounds():
    """The median round of empty sessions is zero, and the mean of an empty round is NaN."""
    assert EstimatorMetricLogger.get_median_round({"model": [[], []]}) == 0

    mean, std = EstimatorMetricLogger.get_mean_std({"model": [[], [.5]]})

    assert math.isnan(mean["model"][0]) and math.isnan(std["model"][0])
    assert mean["model"][1] == .5


def replay_log(session, path, rows):
    """Save a session log of the given (Round, Action, Who) rows to replay."""
    log = LogTable(["Session"])
    bid = str(session.agentA.preference.bids[0])

    for round_number, action, side in rows:
        log.append({"Session": {"Round": round_number, "Action": action, "Who": side, "Time": round_number / 10,
                                "BidContent": bid}})

    log.save(str(path), "CSV")


def test_replay_measures_the_recorded_rounds_and_final_acceptance(session, tmp_path):
    """The replay measures each offer in its recorded round, and the final acceptance."""
    path = tmp_path / "replay.csv"
    replay_log(session, path, [(4, "Offer", "A"), (4, "Offer", "B"), (5, "Offer", "A"), (6, "Offer", "B"),
                               (7, "Accept", "A")])
    replay = SessionReplay(session.agentA, session.agentB, str(path), None, 10, [EstimatorMetricLogger(str(tmp_path))])

    final_row = replay.start()

    assert replay.round == 7
    assert set(final_row["Model"]) == COMBINED_COLUMNS

    loaded = LogTable.load(str(path), "CSV")
    measured = loaded.to_data_frame("Session").loc[loaded.to_data_frame("Model")["AgentAEstimatedRMSE"].notna(),
                                                   "Round"]

    assert measured.to_list() == [4, 4, 5, 6]
    assert session.agentA.estimators[0].updates == session.agentB.estimators[0].updates == 2
    assert session.agentA.estimators[0].measurements == session.agentB.estimators[0].measurements == 5


def test_replay_failure_uses_the_existing_terminal_round(session, tmp_path):
    """The replayed failure ends in the round after the last offer."""
    path = tmp_path / "replay.csv"
    replay_log(session, path, [(0, "Offer", "A"), (0, "Offer", "B"), (1, "Offer", "A"), (1, "Offer", "B")])
    replay = SessionReplay(session.agentA, session.agentB, str(path), None, 10, [EstimatorMetricLogger(str(tmp_path))])

    final_row = replay.start()

    assert final_row["TournamentResults"]["Round"] == replay.round == 2
    assert set(final_row["Model"]) == COMBINED_COLUMNS


def test_replay_overwrites_the_existing_metrics(session, tmp_path):
    """The replay replaces the metrics already in the session log."""
    path = tmp_path / "existing.csv"
    log = LogTable(["Session", "Model"])
    log.append({"Session": {"Round": 0, "Action": "Offer", "Who": "A", "Time": 0.,
                            "BidContent": str(session.agentA.preference.bids[0])}, "Model": metrics(.9)})
    log.save(str(path), "CSV")

    SessionReplay(session.agentA, session.agentB, str(path), None, 10, [EstimatorMetricLogger(str(tmp_path))]).start()

    assert LogTable.load(str(path), "CSV")[0, "Model"]["AgentAEstimatedRMSE"] == .1


# Estimated Bid Space and Estimated Pareto Loggers

def test_estimated_distances_use_the_bid_space_of_each_agent(tmp_path):
    """Each estimated distance is calculated in the bid space of the agent and its opponent model."""
    def preference(values):
        return EditablePreference({"issue": 1.}, {"issue": values})

    pref_a, pref_b = preference({"a": 1., "b": .2}), preference({"a": .3, "b": 1.})
    model_a = SimpleNamespace(name="Model", preference=preference({"a": .1, "b": 1.}))
    model_b = SimpleNamespace(name="Model", preference=preference({"a": 1., "b": .8}))
    session = SimpleNamespace(agentA=SimpleNamespace(preference=pref_a, estimators=[model_a]),
                              agentB=SimpleNamespace(preference=pref_b, estimators=[model_b]))
    offer = Bid({"issue": "a"})

    output = EstimatedBidSpaceLogger(str(tmp_path)).on_offer("A", offer, .1, session)["Model"]

    space_a, space_b = BidSpace(pref_a, model_a.preference), BidSpace(model_b.preference, pref_b)

    assert output["AgentAEstimatedNashDistance"] == pytest.approx(space_a.nash_distance(offer))
    assert output["AgentBEstimatedNashDistance"] == pytest.approx(space_b.nash_distance(offer))
    assert output["AgentAEstimatedKalaiDistance"] == pytest.approx(space_a.kalai_distance(offer))
    assert output["AgentBEstimatedKalaiDistance"] == pytest.approx(space_b.kalai_distance(offer))


@pytest.mark.parametrize("real, estimated, expected", [
    (["a", "b", "c"], ["a", "x"], (1 / 2, 1 / 3, 2 / 5)),
    (["a"], ["b"], (0., 0., 0.)), (["a"], [], (0., 0., 0.)), ([], ["b"], (0., 0., 0.)), ([], [], (0., 0., 0.)),
])
def test_pareto_precision_recall_and_f1(tmp_path, real, estimated, expected):
    """Precision and recall have distinct denominators, disjoint and empty frontiers have zero scores."""
    logger = EstimatedParetoLogger(str(tmp_path))
    logger.real_pareto = real

    assert logger.calculate_error(estimated) == pytest.approx(expected)


SUMMARY_COLUMNS = [
    (EstimatedParetoLogger,
     ["AgentAEstimatedParetoPrecision", "AgentAEstimatedParetoRecall", "AgentAEstimatedParetoF1",
      "AgentBEstimatedParetoPrecision", "AgentBEstimatedParetoRecall", "AgentBEstimatedParetoF1",
      "AgentAEstimatedOpposition", "AgentBEstimatedOpposition",
      "AgentAEstimatedBalanceScore", "AgentBEstimatedBalanceScore"],
     ["EstimatedParetoPrecision", "EstimatedParetoRecall", "EstimatedParetoF1", "EstimatedOpposition",
      "EstimatedBalanceScore"]),
    (EstimatedBidSpaceLogger,
     ["AgentAEstimatedNashDistance", "AgentBEstimatedNashDistance",
      "AgentAEstimatedKalaiDistance", "AgentBEstimatedKalaiDistance"],
     ["EstimatedNashDistance", "EstimatedKalaiDistance"]),
]


def session_end(logger_class, tmp_path, log):
    """Summary of the session log in the namespace of the opponent model."""
    session = SimpleNamespace(agentA=SimpleNamespace(estimators=[SimpleNamespace(name="Model")]), session_log=log)

    return logger_class(str(tmp_path)).on_session_end({}, session)["Model"]


@pytest.mark.parametrize("logger_class, columns, combined", SUMMARY_COLUMNS, ids=["Pareto", "BidSpace"])
def test_summary_ignores_the_missing_values_of_other_loggers(tmp_path, logger_class, columns, combined):
    """Missing values of the other loggers do not change the summary, the rows missing own values are ignored."""
    log = LogTable(["Model"])

    for value in [.25, .75]:
        log.append({"Model": {**dict.fromkeys(columns, value), "AgentAEstimatedSpearman": math.nan}})

    log.append({"Model": {**dict.fromkeys(columns, .9), columns[0]: math.nan, "AgentAEstimatedSpearman": 1.}})

    result = session_end(logger_class, tmp_path, log)

    assert set(result) == set(combined)
    assert all(result[column] == pytest.approx(.5) for column in combined)
    assert math.isnan(log[0, "Model"]["AgentAEstimatedSpearman"]) and len(log) == 3


@pytest.mark.parametrize("logger_class", [EstimatedParetoLogger, EstimatedBidSpaceLogger])
@pytest.mark.parametrize("other_metrics_only", [False, True])
def test_empty_or_unmeasured_namespace_has_zero_summary(tmp_path, logger_class, other_metrics_only):
    """The summary of a session without any own measurement is zero."""
    log = LogTable(["Model"])

    if other_metrics_only:
        log.append({"Model": {"AgentAEstimatedSpearman": math.nan, "AgentAEstimatedRMSE": .25}})

    assert all(value == 0. for value in session_end(logger_class, tmp_path, log).values())


# Moves

@pytest.mark.parametrize("utilities, expected", [
    ((.5, .51, .5, .52), "Silent"), ((.5, .51, .5, .6), "Nice"), ((.6, .5, .4, .4), "Concession"),
    ((.5, .5, .5, .4), "Unfortunate"), ((.5, .6, .4, .4), "Selfish"), ((.5, .51, .5, .4), "Selfish"),
    ((.5, .6, .4, .5), "Fortunate"), ((.5, math.nan, .5, .6), ""),
])
def test_move_follows_the_utility_changes_of_both_agents(utilities, expected):
    """The move is classified by the change of the own and the opponent utility with the threshold 0.03."""
    assert Move.get_move(*utilities) == expected


def test_move_statistics():
    """The distribution, the sensitivity, the awareness and the correlation of the moves."""
    agent, opponent = ["Nice", "Selfish", "Nice", "Silent"], ["Selfish", "Nice", "Nice", "Nice"]

    distribution = Move.get_move_distribution(agent + ["-"])

    assert set(distribution) == set(Move.POSITIVE_MOVES + Move.NEGATIVE_MOVES)
    assert (distribution["Nice"], distribution["Selfish"], distribution["Silent"]) == pytest.approx((.5, .25, .25))
    assert Move.calculate_behavior_sensitivity(agent) == pytest.approx(1.)
    assert Move.calculate_awareness(agent, opponent) == pytest.approx(1 / 3)  # Only the first change is followed
    assert Move.calculate_move_correlation(agent, opponent) == pytest.approx(-1 / 3)  # In the opposite direction


# Estimated Move Logger

def test_move_accuracy_is_written_and_undefined_classes_stay_nan(tmp_path, monkeypatch):
    """Export the move accuracy, and keep the undefined class statistics as NaN without runtime warnings."""
    monkeypatch.setattr(importlib.import_module("nenv.logger.EstimatedMoveLogger"), "draw_heatmap",
                        lambda *args, **kwargs: None)
    (tmp_path / "sessions").mkdir()
    path = tmp_path / "sessions/A_B_Domain0.csv"
    session_log = LogTable(["Session", "Model"])
    session_log.append({"Session": {"Move": "Concession"},
                        "Model": {"AgentAEstimatedMove": "Concession", "AgentBEstimatedMove": "Concession"}})
    session_log.save(str(path), "CSV")
    logger = EstimatedMoveLogger(str(tmp_path))

    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)

        logger.on_tournament_end(tournament(0, DomainName="0", FilePath=str(path)), ["A", "B"], ["0"], ["Model"])
        _, _, _, recall, precision, f1 = logger.calculate([np.zeros((6, 6), dtype=int)], ["Model"])

    exported = pd.read_excel(tmp_path / "opponent model/estimator_move_performance.xlsx")

    assert exported.loc[0, "Accuracy"] == 1. and np.isnan(exported.loc[0, "F1"])
    assert all(np.isnan(value) for values in (recall, precision, f1) for value in values[0].values())


# Statistical Test Logger

def statistical_results(utility, agreement=lambda agent, repeat: True, agents=("X", "Y", "Z1", "Z2", "Z3"),
                        domains=4, repeats=1) -> LogTable:
    """Tournament log of all ordered pairs; *utility(agent, opponent, domain, repeat)* is the utility of the agent."""
    log = LogTable(["TournamentResults"])

    for agent_a in agents:
        for agent_b in agents:
            if agent_a == agent_b:
                continue

            for domain in range(domains):
                for repeat in range(repeats):
                    utility_a = utility(agent_a, agent_b, domain, repeat)
                    utility_b = utility(agent_b, agent_a, domain, repeat)
                    accepted = agreement(agent_a, repeat) and agreement(agent_b, repeat)

                    log.append({"TournamentResults": {
                        "AgentA": agent_a, "AgentB": agent_b, "DomainName": str(domain),
                        "Result": "Agreement" if accepted else "Failure", "Time": .5 if accepted else .9,
                        "AgentAUtility": utility_a, "AgentBUtility": utility_b, "NashDistance": 0.,
                        "ProductScore": utility_a * utility_b, "SocialWelfare": utility_a + utility_b}})

    return log


def statistical_tests(tmp_path, log, agents=("X", "Y", "Z1", "Z2", "Z3"), logger_class=StatisticalTestLogger):
    """Run the statistical tests and read the comparisons, indexed by metric, reference and compared agent."""
    logger_class(str(tmp_path)).on_tournament_end(log, list(agents), [], [])

    return pd.read_excel(tmp_path / "statistical_tests/statistical_tests.xlsx").set_index(
        ["Metric", "ReferenceAgent", "ComparedAgent"]).sort_index()


@pytest.fixture
def no_heatmap(monkeypatch):
    """Capture the heatmaps instead of drawing them."""
    heatmaps = {}

    def capture(data, annotation, significant, labels_x, labels_y, save_path, x_axis_name, y_axis_name, **kwargs):
        heatmaps[Path(save_path).name] = (data, significant, labels_y, x_axis_name, y_axis_name)

    for module in ["nenv.logger.StatisticalTestLogger", "nenv.logger.DomainCorrelationLogger"]:
        monkeypatch.setattr(importlib.import_module(module), "draw_significance_heatmap", capture)

    return heatmaps


def noisy_utility(agent, opponent, domain, repeat):
    """X is 0.2 better than the others, with a noise depending on the agent, opponent and domain."""
    noise = np.random.default_rng([ord(c) for c in agent + opponent] + [domain]).normal(0., .05)

    return (.7 if agent == "X" else .5) + noise


def test_consistent_difference_is_significant_only_on_the_common_opponents(tmp_path, no_heatmap):
    """Detect a consistent difference, and pair the agents only on the common opponents, domains and sides."""
    results = statistical_tests(tmp_path, statistical_results(noisy_utility))

    x_y = results.loc[("Utility", "X", "Y")]
    z1_z2 = results.loc[("Utility", "Z1", "Z2")]

    assert (x_y["Domains"], x_y["Opponents"], x_y["Instances"]) == (4, 3, 4 * 3 * 2)
    assert x_y["MeanDifference"] == pytest.approx(.2, abs=.03) and bool(x_y["Significant"])
    assert x_y["LowerBound"] < x_y["MeanDifference"] < x_y["UpperBound"]
    assert x_y["PValue"] <= x_y["AdjustedPValue"] < StatisticalTestLogger.alpha
    assert not bool(z1_z2["Significant"])


def test_each_comparison_is_in_the_rows_of_both_agents(tmp_path, no_heatmap):
    """*Y - X* is the negative of *X - Y* with the same p-value, but adjusted with the comparisons of Y."""
    results = statistical_tests(tmp_path, statistical_results(noisy_utility))

    x_y, y_x = results.loc[("Utility", "X", "Y")], results.loc[("Utility", "Y", "X")]

    assert y_x["MeanDifference"] == pytest.approx(-x_y["MeanDifference"])
    assert (y_x["LowerBound"], y_x["UpperBound"]) == pytest.approx((-x_y["UpperBound"], -x_y["LowerBound"]))
    assert y_x["PValue"] == pytest.approx(x_y["PValue"])
    assert len(results.loc["Utility"]) == 5 * 4


def test_repetitions_are_averaged_and_failures_take_the_deadline(tmp_path, no_heatmap):
    """Average the repetitions of each instance; the agreement time of a failure is 1.0."""
    log = statistical_results(lambda agent, opponent, domain, repeat: (.4, .6)[repeat] if agent == "X" else .5,
                              agreement=lambda agent, repeat: agent != "X" or repeat == 1, repeats=2)
    results = statistical_tests(tmp_path, log)

    utility = results.loc[("Utility", "X", "Y")]

    assert utility["MeanDifference"] == pytest.approx(0.) and not bool(utility["Significant"])
    assert results.loc[("AgreementRate", "X", "Y"), "MeanDifference"] == pytest.approx(-.5)
    assert results.loc[("AgreementTime", "X", "Y"), "MeanDifference"] == pytest.approx((1. + .5) / 2. - .5)
    assert bool(results.loc[("AgreementRate", "X", "Y"), "Significant"])


def test_too_few_domains_and_opponents_are_not_tested(tmp_path, no_heatmap):
    """Do not test a pair without enough domains or opponents to estimate the variance."""
    agents = ("X", "Y", "Z1", "Z2")
    results = statistical_tests(tmp_path, statistical_results(noisy_utility, agents=agents, domains=1), agents)

    assert results["MeanDifference"].isna().all() and not results["Significant"].any()


def test_holm_correction_skips_the_untested_comparisons(tmp_path):
    """The i-th smallest of m p-values is multiplied by (m - i + 1), and the adjusted p-values stay monotone."""
    class Unadjusted(StatisticalTestLogger):
        holm = False

    p_values = pd.Series([.01, .04, np.nan, .03])

    adjusted = StatisticalTestLogger(str(tmp_path)).adjust(p_values)

    assert adjusted[[0, 1, 3]].tolist() == pytest.approx([.03, .06, .06]) and np.isnan(adjusted[2])
    assert Unadjusted(str(tmp_path)).adjust(p_values).equals(p_values)


def test_holm_correction_is_applied_to_the_row_of_each_reference_agent(tmp_path, no_heatmap):
    """The adjusted p-values of a reference agent are the Holm correction of its own comparisons."""
    results = statistical_tests(tmp_path, statistical_results(noisy_utility))

    for reference in ["X", "Y", "Z1"]:
        row = results.loc[("Utility", reference)]

        assert row["AdjustedPValue"].tolist() == pytest.approx(
            StatisticalTestLogger(str(tmp_path)).adjust(row["PValue"]).tolist())


def test_heatmap_is_antisymmetric_and_sorted(tmp_path, no_heatmap):
    """Each heatmap has *Y - X* as the negative of *X - Y*, the reference agents as rows and the best one at the top."""
    statistical_tests(tmp_path, statistical_results(noisy_utility))

    data, significant, labels, x_axis_name, y_axis_name = no_heatmap["individual_utility"]

    assert set(no_heatmap) == {file_name for _, file_name, _ in StatisticalTestLogger.metrics}
    assert (x_axis_name, y_axis_name) == ("Compared Agent", "Reference Agent")
    assert labels[0] == "X" and np.isnan(np.diag(data)).all() and significant[0][1:].all()
    assert np.allclose(data, -data.T, equal_nan=True)


# Estimator Statistical Test Logger

ESTIMATOR_AGENTS = ("A1", "A2", "A3", "A4")


def estimator_results(rmse, models=("M1", "M2", "M3"), domains=4, repeats=1, smape=False) -> LogTable:
    """Tournament log of all ordered pairs; *rmse(model, agent_a, agent_b, domain, repeat)* is the final RMSE."""
    log = LogTable(["TournamentResults", *models])

    for agent_a in ESTIMATOR_AGENTS:
        for agent_b in ESTIMATOR_AGENTS:
            if agent_a == agent_b:
                continue

            for domain in range(domains):
                for repeat in range(repeats):
                    row = {"TournamentResults": {"AgentA": agent_a, "AgentB": agent_b, "DomainName": str(domain),
                                                 "Result": "Agreement"}}

                    for model in models:
                        value = rmse(model, agent_a, agent_b, domain, repeat)

                        row[model] = {"RMSE": value, "Spearman": 1. - value, "KendallTau": 1. - value,
                                      "Pearson": 1. - value}

                        if smape:
                            row[model]["SMAPE"] = 100. * value

                    log.append(row)

    return log


def estimator_tests(tmp_path, log, models=("M1", "M2", "M3")):
    """Run the statistical tests of the opponent models and read the comparisons."""
    EstimatorStatisticalTestLogger(str(tmp_path)).on_tournament_end(log, list(ESTIMATOR_AGENTS), [], list(models))

    return pd.read_excel(tmp_path / "opponent model/statistical_tests/statistical_tests.xlsx").set_index(
        ["Metric", "ReferenceModel", "ComparedModel"]).sort_index()


def noisy_rmse(model, agent_a, agent_b, domain, repeat):
    """M1 estimates 0.05 better than the others, with a noise depending on the session."""
    noise = np.random.default_rng([ord(c) for c in model + agent_a + agent_b] + [domain]).normal(0., .01)

    return (.10 if model == "M1" else .15) + noise


def test_estimator_tests_pair_the_models_on_the_same_sessions(tmp_path, no_heatmap):
    """Pair the opponent models on every session, and resample the agents, opponent agents and domains."""
    results = estimator_tests(tmp_path, estimator_results(noisy_rmse))

    m1_m2 = results.loc[("RMSE", "M1", "M2")]

    assert (m1_m2["AgentsA"], m1_m2["AgentsB"], m1_m2["Domains"], m1_m2["Instances"]) == (4, 4, 4, 4 * 3 * 4)
    assert m1_m2["MeanDifference"] == pytest.approx(-.05, abs=.01) and bool(m1_m2["Significant"])
    assert bool(results.loc[("Spearman", "M1", "M2"), "Significant"])
    assert not bool(results.loc[("RMSE", "M2", "M3"), "Significant"])


def test_estimator_tests_average_the_repetitions_and_skip_the_unmeasured_sessions(tmp_path, no_heatmap):
    """Average the repetitions of each session; a session without any measurement is not an instance."""
    def rmse(model, agent_a, agent_b, domain, repeat):
        if model == "M1" and domain == 0:
            return np.nan  # Not measured

        return (.1, .3)[repeat] if model == "M1" else .2

    results = estimator_tests(tmp_path, estimator_results(rmse, repeats=2))

    m1_m2 = results.loc[("RMSE", "M1", "M2")]

    assert m1_m2["MeanDifference"] == pytest.approx(0.) and m1_m2["Instances"] == 4 * 3 * 3
    assert m1_m2["Domains"] == 3 and not bool(m1_m2["Significant"])


def test_estimator_heatmaps_compare_the_models(tmp_path, no_heatmap):
    """Draw a heatmap of the models for each metric into the opponent model directory."""
    estimator_tests(tmp_path, estimator_results(noisy_rmse))

    data, significant, labels, x_axis_name, y_axis_name = no_heatmap["RMSE"]

    assert set(no_heatmap) == {"RMSE", "Spearman", "Kendall_Tau", "Pearson"}
    assert (x_axis_name, y_axis_name) == ("Compared Model", "Reference Model")
    assert labels[0] == "M1" and significant[0][1:].all()


def test_estimator_tests_require_two_models(tmp_path, no_heatmap):
    """Nothing is compared with a single opponent model."""
    EstimatorStatisticalTestLogger(str(tmp_path)).on_tournament_end(estimator_results(noisy_rmse, models=("M1",)),
                                                                    list(ESTIMATOR_AGENTS), [], ["M1"])

    assert not (tmp_path / "opponent model/statistical_tests").exists() and not no_heatmap


# Domain Correlation Logger

def write_domains(tmp_path, domains=8):
    """Domain information of the result directory: the opposition increases, the other characteristics are mixed."""
    pd.DataFrame({"DomainName": [str(domain) for domain in range(domains)],
                  "Size": [(domain * 37) % 11 * 100 + 100 for domain in range(domains)],
                  "NumberOfIssue": [domain % 3 + 2 for domain in range(domains)],
                  "Opposition": [.1 + .05 * domain for domain in range(domains)],
                  "AbsBalanceScore": [(domain * 5) % 7 / 100. for domain in range(domains)]}).to_excel(
        tmp_path / "domains.xlsx", sheet_name="domains", index=False)


def domain_correlations(tmp_path, log, agents=("X", "Y", "Z1", "Z2", "Z3")):
    """Run the correlation analysis and read the correlations, indexed by metric, agent and characteristic."""
    DomainCorrelationLogger(str(tmp_path)).on_tournament_end(log, list(agents), [], [])

    return pd.read_excel(tmp_path / "domain_correlations/domain_correlations.xlsx").set_index(
        ["Metric", "Agent", "Characteristic"]).sort_index()


def opposition_utility(agent, opponent, domain, repeat):
    """The utility of X decreases with the opposition (i.e., the domain), the others are noisy."""
    noise = np.random.default_rng([ord(c) for c in agent + opponent] + [domain]).normal(0., .05)

    return (.9 - .05 * domain if agent == "X" else .5) + noise


def test_spearman_correlation_and_exact_permutation_p_value(tmp_path):
    """The correlation equals the Spearman correlation with the ties; the exact p-value counts both directions."""
    logger = DomainCorrelationLogger(str(tmp_path))

    correlation, p_value = logger.correlate(np.array([1., 2., 3., 4., 5.]), np.array([2., 4., 6., 8., 10.]))

    assert correlation == pytest.approx(1.) and p_value == pytest.approx(2. / 120.)

    x, y = np.array([3., 1., 4., 1., 5., 9.]), np.array([2., 7., 1., 8., 2., 8.])

    assert logger.correlate(x, y)[0] == pytest.approx(stats.spearmanr(x, y).statistic)
    assert all(np.isnan(logger.correlate(np.ones(5), np.arange(5.))))
    assert all(np.isnan(logger.correlate(np.arange(2.), np.arange(2.))))


def test_monte_carlo_p_value_is_never_zero(tmp_path):
    """Many domains are tested via random permutations, whose p-value is (count + 1) / (n + 1)."""
    class FewPermutations(DomainCorrelationLogger):
        n_permutations = 99

    correlation, p_value = FewPermutations(str(tmp_path)).correlate(np.arange(20.), np.arange(20.))

    assert correlation == pytest.approx(1.) and p_value == pytest.approx(1. / 100.)


def test_domain_means_are_correlated_with_the_characteristics(tmp_path, no_heatmap):
    """Correlate the domain means of each agent and of all agents, and adjust each agent and metric together."""
    write_domains(tmp_path)

    results = domain_correlations(tmp_path, statistical_results(opposition_utility, domains=8))

    x_opposition = results.loc[("Utility", "X", "Opposition")]

    assert x_opposition["Domains"] == 8 and x_opposition["Spearman"] < -.9
    assert bool(x_opposition["Significant"]) and not results.loc[("Utility", "Y"), "Significant"].any()
    assert len(results.loc[("Utility", "All Agents")]) == 4

    for agent in ["X", "All Agents"]:
        row = results.loc[("Utility", agent)]

        assert row["AdjustedPValue"].tolist() == pytest.approx(
            DomainCorrelationLogger(str(tmp_path)).adjust(row["PValue"]).tolist())


def test_correlation_heatmaps(tmp_path, no_heatmap):
    """Draw a heatmap of the agents and the characteristics for each metric."""
    write_domains(tmp_path)

    domain_correlations(tmp_path, statistical_results(opposition_utility, domains=8))

    data, significant, labels, x_axis_name, y_axis_name = no_heatmap["individual_utility"]

    assert labels == ["All Agents", "X", "Y", "Z1", "Z2", "Z3"] and data.shape == (6, 4)
    assert (x_axis_name, y_axis_name) == ("Domain Characteristic", "Agent")
    assert significant[1][2] and data[1][2] < -.9


def test_missing_characteristics_are_calculated_from_the_domain(tmp_path):
    """A domain which is not in domains.xlsx is analyzed from its profiles."""
    catalog = pd.read_excel("domains/catalog.xlsx", sheet_name="domains", dtype={"DomainName": str})
    expected = catalog.set_index("DomainName").loc["NoNoise_S_OppMed_BalZero_2"]

    characteristics = DomainCorrelationLogger(str(tmp_path)).get_characteristics(["NoNoise_S_OppMed_BalZero_2"])
    calculated = characteristics.loc["NoNoise_S_OppMed_BalZero_2"]

    assert (calculated["Size"], calculated["NumberOfIssue"]) == (expected["Size"], expected["NumberOfIssue"])
    assert calculated["Opposition"] == pytest.approx(expected["Opposition"], abs=1e-3)
    assert calculated["AbsBalanceScore"] == pytest.approx(expected["AbsBalanceScore"], abs=1e-3)


# Estimator Domain Correlation Logger

def test_estimator_domain_correlations(tmp_path, no_heatmap):
    """Correlate the domain means of each opponent model and of all models with the domain characteristics."""
    write_domains(tmp_path)

    def rmse(model, agent_a, agent_b, domain, repeat):
        """The RMSE of M1 increases with the opposition (i.e., the domain), the others are noisy."""
        noise = np.random.default_rng([ord(c) for c in model + agent_a + agent_b] + [domain]).normal(0., .01)

        return (.1 + .02 * domain if model == "M1" else .2) + noise

    models = ["M1", "M2", "M3"]
    EstimatorDomainCorrelationLogger(str(tmp_path)).on_tournament_end(estimator_results(rmse, domains=8),
                                                                      list(ESTIMATOR_AGENTS), [], models)

    results = pd.read_excel(tmp_path / "opponent model/domain_correlations/domain_correlations.xlsx").set_index(
        ["Metric", "Model", "Characteristic"]).sort_index()

    m1_opposition = results.loc[("RMSE", "M1", "Opposition")]

    assert m1_opposition["Domains"] == 8 and m1_opposition["Spearman"] > .9 and bool(m1_opposition["Significant"])
    assert bool(results.loc[("Spearman", "M1", "Opposition"), "Significant"])  # Spearman = 1 - RMSE
    assert not results.loc[("RMSE", "M2"), "Significant"].any()
    assert len(results.loc[("RMSE", "All Models")]) == 4

    data, significant, labels, x_axis_name, y_axis_name = no_heatmap["RMSE"]

    assert labels == ["All Models"] + models and (x_axis_name, y_axis_name) == ("Domain Characteristic", "Model")
    assert set(no_heatmap) == {"RMSE", "Spearman", "Kendall_Tau", "Pearson"}


# Stars & logged metrics

def test_stars_of_the_adjusted_p_values(tmp_path):
    """Three, two and one star below 0.01, 0.05 and 0.1; nothing otherwise or for the untested ones."""
    logger = StatisticalTestLogger(str(tmp_path))

    assert [logger.stars(p_value) for p_value in [.001, .01, .03, .05, .07, .1, .5, np.nan]] == \
           ["***", "**", "**", "*", "*", "", "", ""]


def test_stars_are_written_next_to_the_adjusted_p_values(tmp_path, monkeypatch):
    """The Excel files have the stars, and the heatmap cells show them after the adjusted p-values."""
    annotations = {}

    def capture(data, annotation, significant, labels_x, labels_y, save_path, *args, **kwargs):
        annotations[Path(save_path).parent.name + "/" + Path(save_path).name] = annotation

    for module in ["nenv.logger.StatisticalTestLogger", "nenv.logger.DomainCorrelationLogger"]:
        monkeypatch.setattr(importlib.import_module(module), "draw_significance_heatmap", capture)
    write_domains(tmp_path)
    log = statistical_results(opposition_utility, domains=8)

    results = statistical_tests(tmp_path, log)
    correlations = domain_correlations(tmp_path, log)

    for frame in [results, correlations]:
        expected = frame["AdjustedPValue"].map(StatisticalTestLogger(str(tmp_path)).stars)

        assert frame["Stars"].fillna("").tolist() == expected.tolist()

    assert any(cell.endswith("**") for row in annotations["statistical_tests/individual_utility"] for cell in row)
    assert any(cell.endswith("***") for row in annotations["domain_correlations/individual_utility"] for cell in row)


@pytest.mark.parametrize("smape", [False, True])
def test_estimator_loggers_analyze_only_the_logged_metrics(tmp_path, no_heatmap, smape):
    """SMAPE is analyzed only if it is logged."""
    write_domains(tmp_path)
    log = estimator_results(noisy_rmse, domains=8, smape=smape)
    models = ["M1", "M2", "M3"]

    EstimatorStatisticalTestLogger(str(tmp_path)).on_tournament_end(log, list(ESTIMATOR_AGENTS), [], models)
    EstimatorDomainCorrelationLogger(str(tmp_path)).on_tournament_end(log, list(ESTIMATOR_AGENTS), [], models)

    tests = pd.read_excel(tmp_path / "opponent model/statistical_tests/statistical_tests.xlsx")
    correlations = pd.read_excel(tmp_path / "opponent model/domain_correlations/domain_correlations.xlsx")
    metrics = {"RMSE", "Spearman", "KendallTau", "Pearson"} | ({"SMAPE"} if smape else set())

    assert set(tests["Metric"]) == metrics and set(correlations["Metric"]) == metrics
    assert ("SMAPE" in no_heatmap) == smape

    if smape:
        smape_m1_m2 = tests.set_index(["Metric", "ReferenceModel", "ComparedModel"]).loc[("SMAPE", "M1", "M2")]

        assert smape_m1_m2["MeanDifference"] == pytest.approx(-5., abs=1.) and bool(smape_m1_m2["Significant"])
