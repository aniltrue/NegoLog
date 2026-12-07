from nenv.logger.AbstractLogger import AbstractLogger, LogTable
from nenv.logger.EstimatorOnlyFinalMetricLogger import EstimatorOnlyFinalMetricLogger
from nenv.logger.StatisticalTestLogger import StatisticalTestLogger
from typing import List, FrozenSet, Tuple, Type
import pandas as pd


class EstimatorStatisticalTestLogger(StatisticalTestLogger):
    """
        EstimatorStatisticalTestLogger tests whether the performance differences between the opponent models are
        statistically significant. Each opponent model is compared with the others on the final RMSE, Spearman,
        Kendall-Tau, Pearson and SMAPE (if it is logged) results via the crossed bootstrap [OwenEckles2012]_ with the
        Holm correction, as in *StatisticalTestLogger*.

        **Pairing**: All opponent models observe the same offers in a session; thus, models *X* and *Y* are compared
        on the same *instances*, i.e., the same agent, opponent agent, domain and side (i.e., the session of *AgentA*
        against *AgentB* in a domain). The repetitions of an instance are averaged first. The metric of a session is
        the average of the opponent models of both agents at the end of the session (i.e., *combined* metric).

        **Why crossed bootstrap**: The instances sharing an agent, an opponent agent or a domain are correlated,
        since the estimation depends on the strategies of both agents and the domain. The crossed bootstrap
        resamples *AgentA*, *AgentB* and the domains independently, so all sources of dependency are included in the
        variance [OwenEckles2012]_. The side is not resampled, since it has only two levels.

        **Holm correction**: Each opponent model is a *reference model* in its own row of the heatmaps. The p-values
        of the comparisons of a reference model with the others are adjusted together via the Holm correction.
        Therefore, the reference model (e.g., the proposed opponent model) must be chosen before seeing the results.

        **Outputs** (in *opponent model/statistical_tests/*):
            - **Heatmaps**: For each metric, the mean difference of the reference model (row) against the compared
              model (column), with the adjusted p-value and its stars below. The significant differences are bold.
            - **statistical_tests.xlsx**: All comparisons with the number of agents, opponent agents, domains and
              instances, the mean difference, standard error, confidence interval (not adjusted), p-value, adjusted
              p-value and stars.

        **Metrics**: Only the metrics in the logs are analyzed. For example, SMAPE is analyzed only if the opponent
        model namespaces have a *SMAPE* column (e.g., logged by a sub-class of *EstimatorOnlyFinalMetricLogger*).

        **Note**: It requires *EstimatorOnlyFinalMetricLogger* or *EstimatorMetricLogger* for the final metrics of
        the opponent models.

        .. [OwenEckles2012] Owen, A. B., Eckles, D. (2012). Bootstrapping data arrays of arbitrary order. The Annals of Applied Statistics, 6(3), 895-927. <https://doi.org/10.1214/12-AOAS547>
    """
    metrics: List[Tuple[str, str, bool]] = [
        ("RMSE", "RMSE", True),
        ("Spearman", "Spearman", False),
        ("KendallTau", "Kendall_Tau", False),
        ("Pearson", "Pearson", False),
        ("SMAPE", "SMAPE", True)
    ]                                           #: Metric column, graph file name and whether lower is better
    factors: List[Tuple[str, str]] = [
        ("AgentA", "AgentsA"),
        ("AgentB", "AgentsB"),
        ("DomainName", "Domains")
    ]                                           #: Resampled factors: Instance index level and its column name
    entity: str = "Model"                       #: Name of the compared entities
    directory: str = "opponent model/statistical_tests"     #: Directory of the outputs

    @staticmethod
    def dependencies() -> FrozenSet[Type[AbstractLogger]]:
        return frozenset({EstimatorOnlyFinalMetricLogger})

    def get_names(self, agent_names: List[str], estimator_names: List[str]) -> List[str]:
        """
            This method provides the names of the compared entities.

            :param agent_names: List of agent names in the tournament
            :param estimator_names: List of estimator names in the tournament
            :return: Estimator names
        """
        return estimator_names

    def get_instances(self, tournament_logs: LogTable, names: List[str]) -> pd.DataFrame:
        """
            This method generates the final metrics of each opponent model for each instance (AgentA, AgentB and
            domain). The repetitions of an instance are averaged.

            :param tournament_logs: Tournament logs
            :param names: Estimator names
            :return: Metrics indexed by *Model*, *AgentA*, *AgentB* and *DomainName*
        """
        tournament_results = tournament_logs.to_data_frame("TournamentResults")

        models = []

        for name in names:
            # Only the logged metrics; a session without any measurement (e.g., an error) has no metric (NaN)
            results = tournament_logs.to_data_frame(name)
            metrics = [metric for metric, _, _ in self.metrics if metric in results.columns]

            models.append(pd.DataFrame({
                "Model": name,
                "AgentA": tournament_results["AgentA"].astype(str),
                "AgentB": tournament_results["AgentB"].astype(str),
                "DomainName": tournament_results["DomainName"].astype(str),
                **{metric: pd.to_numeric(results[metric]) for metric in metrics}
            }))

        return pd.concat(models).groupby(["Model", "AgentA", "AgentB", "DomainName"]).mean()

    def get_differences(self, instances: pd.DataFrame, name_x: str, name_y: str) -> pd.DataFrame:
        """
            This method provides the paired differences (*X - Y*) on the same session (i.e., AgentA, AgentB and
            domain).

            :param instances: Metrics of each instance
            :param name_x: Name of the opponent model X
            :param name_y: Name of the opponent model Y
            :return: Differences of each paired instance
        """
        return instances.loc[name_x] - instances.loc[name_y]
