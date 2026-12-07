from nenv.logger.AbstractLogger import Bid, Session, LogRow, LogTable
from nenv.logger.EstimatorOnlyFinalMetricLogger import EstimatorOnlyFinalMetricLogger
import os
from nenv.utils.tournament_graphs import draw_line
from typing import List, Tuple, Dict
import numpy as np


class EstimatorMetricLogger(EstimatorOnlyFinalMetricLogger):
    """
        EstimatorMetricLogger logs the performance of each Estimator round by round, via the RMSE, Spearman,
        Kendall-Tau and Pearson metrics, which are commonly used for the evaluation of an opponent model.
        [Baarslag2013]_ [Keskin2023]_

        At the end of tournament, it generates overall results containing these metric results. It also draws the
        necessary plots.

        **Note**: This logger increases the computational time due to the expensive calculation of the metrics. If you
        have strict time for the tournament run, you can look *EstimatorOnlyFinalMetricLogger* which is a cheaper
        version of this logger. Since it extends *EstimatorOnlyFinalMetricLogger*, it also satisfies the loggers
        depending on the final metrics (e.g., *EstimatorStatisticalTestLogger*).

        .. [Baarslag2013] Tim Baarslag, Mark J.C. Hendrikx, Koen V. Hindriks, and Catholijn M. Jonker. Predicting the performance of opponent models in automated negotiation. In International Joint Conferences on Web Intelligence (WI) and Intelligent Agent Technologies (IAT), 2013 IEEE/WIC/ACM, volume 2, pages 59–66, 2013.
        .. [Keskin2023] Mehmet Onur Keskin, Berk Buzcu, and Reyhan Aydoğan. Conflict-based negotiation strategy for human-agent negotiation. Applied Intelligence, 53(24):29741–29757, dec 2023.

    """

    def on_offer(self, agent: str, offer: Bid, time: float, session: Session) -> LogRow:
        return self.get_metrics(session.agentA, session.agentB)

    def on_tournament_end(self, tournament_logs: LogTable, agent_names: List[str], domain_names: List[str], estimator_names: List[str]):
        if len(estimator_names) == 0:
            return

        if not os.path.exists(self.get_path("opponent model/")):
            os.makedirs(self.get_path("opponent model/"))

        self.extract_estimator_summary(tournament_logs, estimator_names)
        rmse, spearman, kendall, pearson = self.get_estimator_results(tournament_logs, estimator_names)

        self.draw(rmse, spearman, kendall, pearson)

    def get_estimator_results(self, tournament_logs: LogTable, estimator_names: List[str]) -> Tuple[Dict[str, List[List[float]]], Dict[str, List[List[float]]], Dict[str, List[List[float]]], Dict[str, List[List[float]]]]:
        tournament_results = tournament_logs.to_data_frame("TournamentResults")

        max_round = int(tournament_results["Round"].max())

        metrics = ["RMSE", "Spearman", "KendallTau", "Pearson"]
        results = {metric: {name: [[] for _ in range(max_round + 1)] for name in estimator_names} for metric in metrics}

        for row in tournament_results.to_dict("records"):
            session_log = self.load_session_log(row)
            session = session_log.to_data_frame("Session").reindex(columns=["Round", "Action"])

            before_acceptance = ~session["Action"].eq("Accept").cummax()  # Rows until the acceptance

            for estimator_name in estimator_names:
                if estimator_name not in session_log:  # No measurement
                    continue

                estimator_log = session_log.to_data_frame(estimator_name).reindex(
                    columns=[f"Agent{agent}Estimated{metric}" for agent in "AB" for metric in metrics])

                # Skip the rows without any metric result
                measured = before_acceptance & estimator_log[[f"AgentAEstimated{metric}" for metric in metrics]].notna().any(axis=1)

                rounds = session.loc[measured, "Round"].astype(int).to_numpy()

                for metric in metrics:
                    values_a = estimator_log.loc[measured, f"AgentAEstimated{metric}"].to_numpy()
                    values_b = estimator_log.loc[measured, f"AgentBEstimated{metric}"].to_numpy()

                    for _round, value_a, value_b in zip(rounds, values_a, values_b):
                        results[metric][estimator_name][_round].extend((value_a, value_b))

        return results["RMSE"], results["Spearman"], results["KendallTau"], results["Pearson"]

    def draw(self, rmse: Dict[str, List[List[float]]], spearman: Dict[str, List[List[float]]],
             kendall: Dict[str, List[List[float]]], pearson: Dict[str, List[List[float]]]):
        if not any(values for rounds in rmse.values() for values in rounds):
            return  # No offers were measured, so there is no curve to plot.
        rmse_mean, _ = self.get_mean_std(rmse)
        spearman_mean, _ = self.get_mean_std(spearman)
        kendall_mean, _ = self.get_mean_std(kendall)
        pearson_mean, _ = self.get_mean_std(pearson)

        draw_line(rmse_mean, self.get_path("opponent model/estimator_rmse"), "Rounds", "RMSE")
        draw_line(spearman_mean, self.get_path("opponent model/estimator_spearman"), "Rounds", "Spearman")
        draw_line(kendall_mean, self.get_path("opponent model/estimator_kendall_tau"), "Rounds", "KendallTau")
        draw_line(pearson_mean, self.get_path("opponent model/estimator_pearson"), "Rounds", "Pearson")

        # After median round, these metrics may mislead since the number of session dramatically decreases.
        median_round = self.get_median_round(rmse)

        # Slice the plotted means without modifying the caller's observations.
        rmse_mean = {name: values[:median_round] for name, values in rmse_mean.items()}
        spearman_mean = {name: values[:median_round] for name, values in spearman_mean.items()}
        kendall_mean = {name: values[:median_round] for name, values in kendall_mean.items()}
        pearson_mean = {name: values[:median_round] for name, values in pearson_mean.items()}

        draw_line(rmse_mean, self.get_path("opponent model/estimator_rmse_until_median_round"), "Rounds", "RMSE")
        draw_line(spearman_mean, self.get_path("opponent model/estimator_spearman_until_median_round"), "Rounds",
                  "Spearman")
        draw_line(kendall_mean, self.get_path("opponent model/estimator_kendall_tau_until_median_round"), "Rounds",
                  "KendallTau")
        draw_line(pearson_mean, self.get_path("opponent model/estimator_pearson_until_median_round"), "Rounds", "Pearson")

    @staticmethod
    def get_median_round(results: Dict[str, List[List[float]]]) -> int:
        counts = []

        for estimator_name, rounds in results.items():
            for i, results in enumerate(rounds):
                for j in range(len(results)):
                    counts.append(i)

            break

        return round(float(np.median(counts))) if counts else 0

    @staticmethod
    def get_mean_std(results: Dict[str, List[List[float]]]) -> Tuple[Dict[str, List[float]], Dict[str, List[float]]]:
        means, std = {}, {}

        for estimator_name, rounds in results.items():
            means[estimator_name] = []
            std[estimator_name] = []

            for result in rounds:
                means[estimator_name].append(float(np.mean(result)) if result else np.nan)
                std[estimator_name].append(float(np.std(result)) if result else np.nan)

        return means, std
