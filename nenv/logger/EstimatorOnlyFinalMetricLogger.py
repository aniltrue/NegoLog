from nenv.logger.AbstractLogger import AbstractLogger, Bid, Session, LogRow, LogTable
import os
from nenv.Agent import AbstractAgent
from typing import List
import numpy as np
import pandas as pd


class EstimatorOnlyFinalMetricLogger(AbstractLogger):
    """
        EstimatorOnlyFinalMetricLogger is a cheaper (in terms of computational time) version of EstimatorMetricLogger.
        It logs *RMSE*, *Kendall-Tau*, *Spearman* and *Pearson* results of all Estimators only when the session ends instead of
        round by round. Therefore, it cannot plot metric results round by round.
    """

    def on_agreement(self, agent: str, offer: Bid, time: float, session: Session) -> LogRow:
        return self.get_combined_metrics(session.agentA, session.agentB)

    def on_failure(self, time: float, session: Session) -> LogRow:
        return self.get_combined_metrics(session.agentA, session.agentB)

    def on_tournament_end(self, tournament_logs: LogTable, agent_names: List[str], domain_names: List[str], estimator_names: List[str]):
        if len(estimator_names) == 0:
            return

        if not os.path.exists(self.get_path("opponent model/")):
            os.makedirs(self.get_path("opponent model/"))

        self.extract_estimator_summary(tournament_logs, estimator_names)

    def get_metrics(self, agent_a: AbstractAgent, agent_b: AbstractAgent) -> LogRow:
        row = {}

        for estimator_id in range(len(agent_a.estimators)):
            rmseA, spearmanA, kendallA, pearsonA, _ = agent_a.estimators[estimator_id].calculate_error(agent_b.preference, return_smape=False)
            rmseB, spearmanB, kendallB, pearsonB, _ = agent_b.estimators[estimator_id].calculate_error(agent_a.preference, return_smape=False)

            log = {
                "AgentAEstimatedRMSE": rmseA,
                "AgentBEstimatedRMSE": rmseB,
                "AgentAEstimatedSpearman": spearmanA,
                "AgentBEstimatedSpearman": spearmanB,
                "AgentAEstimatedKendallTau": kendallA,
                "AgentBEstimatedKendallTau": kendallB,
                "AgentAEstimatedPearson": pearsonA,
                "AgentBEstimatedPearson": pearsonB,
                "RMSE": (rmseA + rmseB) / 2.,
                "Spearman": (spearmanA + spearmanB) / 2.,
                "KendallTau": (kendallA + kendallB) / 2.,
                "Pearson": (pearsonA + pearsonB) / 2.
            }

            row[agent_a.estimators[estimator_id].name] = log

        return row

    def get_combined_metrics(self, agent_a: AbstractAgent, agent_b: AbstractAgent) -> LogRow:
        """
            Only the combined (i.e., average of AgentA and AgentB) metrics are logged into the tournament logs.
        """
        return {estimator_name: {metric: log[metric] for metric in ["RMSE", "Spearman", "KendallTau", "Pearson"]}
                for estimator_name, log in self.get_metrics(agent_a, agent_b).items()}

    def extract_estimator_summary(self, tournament_logs: LogTable, estimator_names: List[str]):
        summary = pd.DataFrame(
            columns=["EstimatorName", "Avg.RMSE", "Std.RMSE", "Avg.Spearman", "Std.Spearman", "Avg.KendallTau",
                     "Std.KendallTau", "Avg.Pearson", "Std.Pearson"]
        )

        for i in range(len(estimator_names)):
            RMSE, spearman, kendall, pearson = [], [], [], []
            results = tournament_logs.to_data_frame(estimator_names[i])

            RMSE.extend(results["RMSE"].to_list())
            spearman.extend(results["Spearman"].to_list())
            kendall.extend(results["KendallTau"].to_list())
            pearson.extend(results["Pearson"].to_list())

            summary.loc[i] = {
                "EstimatorName": estimator_names[i],
                "Avg.RMSE": np.mean(RMSE),
                "Std.RMSE": np.std(RMSE),
                "Avg.Spearman": np.mean(spearman),
                "Std.Spearman": np.std(spearman),
                "Avg.KendallTau": np.mean(kendall),
                "Std.KendallTau": np.std(kendall),
                "Avg.Pearson": np.mean(pearson),
                "Std.Pearson": np.std(pearson)
            }

        summary = summary.sort_values(by="Avg.RMSE", ascending=True)

        summary.to_excel(self.get_path("opponent model/estimator_summary.xlsx"), sheet_name="EstimatorSummary")
