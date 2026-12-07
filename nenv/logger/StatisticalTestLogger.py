from nenv.logger.AbstractLogger import AbstractLogger, LogTable
from nenv.logger.BidSpaceLogger import BidSpaceLogger
from nenv.utils.tournament_graphs import draw_significance_heatmap
from typing import Any, Dict, List, FrozenSet, Tuple, Type
from scipy.stats import norm
import numpy as np
import pandas as pd
import os


class StatisticalTestLogger(AbstractLogger):
    """
        StatisticalTestLogger tests whether the performance differences between the agents are statistically
        significant. Each agent is compared with the others on individual utility, opponent utility, Nash distance,
        product score, social welfare, agreement rate and agreement time via the crossed bootstrap [Owen2007]_ with
        the Holm correction [Holm1979]_.

        **Pairing**: Agents *X* and *Y* are compared on the same *instances*, i.e., the same opponent, domain and
        side. The repetitions of an instance are averaged first. Only the common opponents are considered (i.e., the
        sessions between *X* and *Y* are excluded). The agreement time of a session without any agreement is *1.0*
        (i.e., the deadline), and the agreement rate of an instance is the ratio of its repetitions with an agreement.

        **Why crossed bootstrap**: The instances are not independent: The instances sharing a domain, or sharing an
        opponent, are correlated. The classical paired tests (e.g., paired t-test and Wilcoxon signed-rank test)
        assume independent pairs; thus, they underestimate the variance and report too many significant differences.
        The crossed (i.e., *pigeonhole*) bootstrap resamples the domains and the opponents independently, so both
        sources of dependency are included in the variance. Its variance estimate is mildly conservative [Owen2007]_.

        **Test**: The mean paired difference (*X - Y*) is estimated over the instances, and its standard error is
        estimated via the crossed bootstrap. The two-sided p-value is calculated from the normal distribution, since
        the small tails of the corrected levels are too small to estimate from the bootstrap samples directly.

        **Holm correction**: Each agent is a *reference agent* in its own row of the heatmaps. The p-values of the
        comparisons of a reference agent with the others are adjusted together via the Holm correction, which controls
        the probability of any false significance in that row, and is always at least as powerful as the Bonferroni
        correction [Holm1979]_. Therefore, the reference agent (e.g., the proposed agent) must be chosen before seeing
        the results; choosing the agent with the best looking row invalidates the correction.

        **Small tournaments**: A factor with a single level (e.g., a tournament with a single domain) is not
        resampled; thus, the conclusion holds only for that domain. A pair is not tested if none of the resampled
        factors has at least *min_levels* levels.

        **Outputs** (in *statistical_tests/*):
            - **Heatmaps**: For each metric, the mean difference of the reference agent (row) against the compared
              agent (column), with the adjusted p-value and its stars below. The significant differences are bold.
            - **statistical_tests.xlsx**: All comparisons with the number of domains, opponents and instances, the
              mean difference, standard error, confidence interval (not adjusted), p-value, adjusted p-value and
              stars.

        **Stars**: The adjusted p-values below 0.01, 0.05 and 0.1 get three, two and one star, respectively
        (*star_levels*). With the default *alpha*, the bold differences have at least two stars.

        **Metrics**: Only the metrics in the logs are analyzed.

        **Parameters**: The class variables (e.g., *alpha* and *n_bootstrap*) can be changed in a sub-class.

        **Note**: It requires *BidSpaceLogger* for the Nash distances.

        .. [Owen2007] Owen, A. B. (2007). The pigeonhole bootstrap. The Annals of Applied Statistics, 1(2), 386-411. <https://doi.org/10.1214/07-AOAS122>
        .. [Holm1979] Holm, S. (1979). A simple sequentially rejective multiple test procedure. Scandinavian Journal of Statistics, 6(2), 65-70. <https://www.jstor.org/stable/4615733>
    """
    alpha: float = 0.05                         #: Significance level of each reference
    holm: bool = True                           #: Whether the Holm correction is applied
    n_bootstrap: int = 10000                    #: Number of bootstrap samples for each pair
    min_levels: int = 3                         #: Min. number of levels of a resampled factor to test a pair
    seed: int = 42                              #: Random seed of the bootstrap for reproducibility
    star_levels: List[Tuple[float, str]] = [
        (0.01, "***"),
        (0.05, "**"),
        (0.1, "*")
    ]                                           #: Stars of the adjusted p-values below each level
    metrics: List[Tuple[str, str, bool]] = [
        ("Utility", "individual_utility", False),
        ("OpponentUtility", "opponent_utility", False),
        ("NashDistance", "nash_distance", True),
        ("ProductScore", "product_score", False),
        ("SocialWelfare", "social_welfare", False),
        ("AgreementRate", "agreement_rate", False),
        ("AgreementTime", "agreement_time", True)
    ]                                           #: Metric column, graph file name and whether lower is better
    factors: List[Tuple[str, str]] = [
        ("DomainName", "Domains"),
        ("Opponent", "Opponents")
    ]                                           #: Resampled factors: Instance index level and its column name
    entity: str = "Agent"                       #: Name of the compared entities
    directory: str = "statistical_tests"        #: Directory of the outputs

    @staticmethod
    def dependencies() -> FrozenSet[Type[AbstractLogger]]:
        return frozenset({BidSpaceLogger})

    def on_tournament_end(self, tournament_logs: LogTable, agent_names: List[str], domain_names: List[str],
                          estimator_names: List[str]):
        names = self.get_names(agent_names, estimator_names)

        if len(names) < 2 or "TournamentResults" not in tournament_logs or len(tournament_logs) == 0:
            return

        if not os.path.exists(self.get_path(self.directory)):
            os.makedirs(self.get_path(self.directory))

        instances = self.get_instances(tournament_logs, names)
        metrics = [metric for metric in self.metrics if metric[0] in instances.columns]  # Only the logged metrics

        reference, compared = f"Reference{self.entity}", f"Compared{self.entity}"

        rows = []

        for i, name_x in enumerate(names):
            for name_y in names[i + 1:]:
                for row in self.compare(instances, name_x, name_y):
                    # Each one is the reference in its own row; Y - X is the negative of X - Y
                    rows.append({reference: name_x, compared: name_y, **row})
                    rows.append({reference: name_y, compared: name_x, **row,
                                 "MeanDifference": -row["MeanDifference"]})

        results = pd.DataFrame(rows, columns=["Metric", reference, compared] +
                                             [column for _, column in self.factors] +
                                             ["Instances", "MeanDifference", "StdError", "PValue"])

        # Confidence interval without any correction
        z = norm.ppf(1. - self.alpha / 2.)
        results.insert(len(results.columns) - 1, "LowerBound", results["MeanDifference"] - z * results["StdError"])
        results.insert(len(results.columns) - 1, "UpperBound", results["MeanDifference"] + z * results["StdError"])

        # Holm correction for the comparisons of each reference
        results["AdjustedPValue"] = results.groupby(["Metric", reference])["PValue"].transform(self.adjust)
        results["Stars"] = results["AdjustedPValue"].map(self.stars)
        results["Significant"] = results["AdjustedPValue"] < self.alpha  # Untested pairs (NaN) are not significant

        # Ordered by the metrics and the names
        order = {name: i for i, name in enumerate([metric for metric, _, _ in metrics] + names)}
        results = results.sort_values(by=["Metric", reference, compared], key=lambda column: column.map(order),
                                      kind="stable")

        results.to_excel(self.get_path(os.path.join(self.directory, "statistical_tests.xlsx")),
                         sheet_name="Comparisons", index=False)

        for metric, file_name, lower_is_better in metrics:
            self.draw(results.loc[results["Metric"] == metric], names, file_name, lower_is_better)

    def get_names(self, agent_names: List[str], estimator_names: List[str]) -> List[str]:
        """
            This method provides the names of the compared entities.

            :param agent_names: List of agent names in the tournament
            :param estimator_names: List of estimator names in the tournament
            :return: Agent names
        """
        return agent_names

    def get_instances(self, tournament_logs: LogTable, names: List[str]) -> pd.DataFrame:
        """
            This method generates the metrics of each instance (agent, opponent, domain and side). The repetitions of
            an instance are averaged.

            :param tournament_logs: Tournament logs
            :param names: Agent names
            :return: Metrics indexed by *Agent*, *Opponent*, *DomainName* and *Side*
        """
        tournament_results = tournament_logs.to_data_frame("TournamentResults")

        agreement = (tournament_results["Result"] == "Agreement").astype(float)

        # The agreement time of a session without any agreement is the deadline
        agreement_time = pd.to_numeric(tournament_results["Time"]).where(agreement == 1., 1.)

        sides = []

        for side, agent, opponent in [("A", "AgentA", "AgentB"), ("B", "AgentB", "AgentA")]:
            sides.append(pd.DataFrame({
                "Agent": tournament_results[agent].astype(str),
                "Opponent": tournament_results[opponent].astype(str),
                "DomainName": tournament_results["DomainName"].astype(str),
                "Side": side,
                "Utility": pd.to_numeric(tournament_results[f"{agent}Utility"]),
                "OpponentUtility": pd.to_numeric(tournament_results[f"{opponent}Utility"]),
                "NashDistance": pd.to_numeric(tournament_results["NashDistance"]),
                "ProductScore": pd.to_numeric(tournament_results["ProductScore"]),
                "SocialWelfare": pd.to_numeric(tournament_results["SocialWelfare"]),
                "AgreementRate": agreement,
                "AgreementTime": agreement_time
            }))

        return pd.concat(sides).groupby(["Agent", "Opponent", "DomainName", "Side"]).mean()

    def get_differences(self, instances: pd.DataFrame, name_x: str, name_y: str) -> pd.DataFrame:
        """
            This method provides the paired differences (*X - Y*) on the same opponent, domain and side. Only the
            common opponents are considered.

            :param instances: Metrics of each instance
            :param name_x: Name of the agent X
            :param name_y: Name of the agent Y
            :return: Differences of each paired instance
        """
        differences = instances.loc[name_x] - instances.loc[name_y]

        return differences.loc[~differences.index.get_level_values("Opponent").isin([name_x, name_y])]

    def compare(self, instances: pd.DataFrame, name_x: str, name_y: str) -> List[Dict[str, Any]]:
        """
            This method compares X with Y on each metric via the crossed bootstrap.

            :param instances: Metrics of each instance
            :param name_x: Name of X, i.e., the reference
            :param name_y: Name of Y, i.e., the compared one
            :return: A row for each metric
        """
        names = instances.index.get_level_values(0).unique()

        if name_x in names and name_y in names:
            differences = self.get_differences(instances, name_x, name_y)
        else:
            differences = instances.iloc[0:0].droplevel(0)

        differences = differences.dropna(how="all")

        # Level of each instance for each resampled factor
        indices, levels = [], []

        for factor, _ in self.factors:
            index, level = pd.factorize(differences.index.get_level_values(factor))
            indices.append(index)
            levels.append(len(level))

        if len(differences) > 0:
            # Crossed bootstrap: Each factor is resampled independently, the same for each metric
            rng = np.random.default_rng(self.seed)
            counts = [rng.multinomial(level, np.full(level, 1. / level), size=self.n_bootstrap).astype(float)
                      for level in levels]

        rows = []

        for metric in [metric for metric, _, _ in self.metrics if metric in differences.columns]:
            values = differences[metric].to_numpy(dtype=float)
            valid = ~np.isnan(values)

            # Sum and count of the differences in each cell (i.e., combination of the factor levels)
            total = np.zeros(levels)
            count = np.zeros(levels)
            np.add.at(total, tuple(index[valid] for index in indices), values[valid])
            np.add.at(count, tuple(index[valid] for index in indices), 1.)

            # Number of levels with any instance for each factor
            n_levels = [int((count.sum(axis=tuple(j for j in range(len(levels)) if j != i)) > 0).sum())
                        for i in range(len(levels))]

            row = {"Metric": metric, **{column: n for (_, column), n in zip(self.factors, n_levels)},
                   "Instances": int(valid.sum()), "MeanDifference": np.nan, "StdError": np.nan, "PValue": np.nan}

            rows.append(row)

            if row["Instances"] == 0 or max(n_levels) < self.min_levels:  # Not enough data
                continue

            # Sum and count of each bootstrap sample, weighted by the number of times each cell is drawn
            sums = []

            for array in [total, count]:
                weighted = counts[0] @ array.reshape(levels[0], -1)

                for i in range(1, len(levels)):
                    weighted = np.einsum("bij,bi->bj", weighted.reshape(self.n_bootstrap, levels[i], -1), counts[i])

                sums.append(weighted.ravel())

            numerator, denominator = sums
            estimates = numerator[denominator > 0] / denominator[denominator > 0]  # A sample may miss every cell

            mean = total.sum() / count.sum()
            std_error = float(np.std(estimates, ddof=1))

            row["MeanDifference"] = mean
            row["StdError"] = std_error

            if std_error > 0.:
                row["PValue"] = float(2. * norm.sf(abs(mean) / std_error))
            else:  # Every bootstrap sample has the same difference
                row["PValue"] = 1. if mean == 0. else 0.

        return rows

    def stars(self, p_value: float) -> str:
        """
            This method provides the stars of the given adjusted p-value via *star_levels*.

            :param p_value: Adjusted p-value
            :return: Stars, empty if it is not below any level (or NaN)
        """
        for level, stars in self.star_levels:
            if p_value < level:
                return stars

        return ""

    def adjust(self, p_values: pd.Series) -> pd.Series:
        """
            This method adjusts the p-values of the comparisons of a reference via the Holm correction. The untested
            comparisons (NaN) are not counted.

            :param p_values: p-values of the comparisons of a reference
            :return: Adjusted p-values
        """
        if not self.holm:
            return p_values

        values = p_values.to_numpy(dtype=float)
        tested = np.flatnonzero(~np.isnan(values))
        order = tested[np.argsort(values[tested], kind="stable")]

        # i-th smallest p-value is multiplied by (m - i), and the adjusted p-values are kept monotone
        adjusted = np.full(len(values), np.nan)
        adjusted[order] = np.minimum(1., np.maximum.accumulate((len(order) - np.arange(len(order))) * values[order]))

        return pd.Series(adjusted, index=p_values.index)

    def draw(self, results: pd.DataFrame, names: List[str], file_name: str, lower_is_better: bool):
        """
            This method draws the heatmap of the comparisons of a metric.

            :param results: Comparisons of the metric
            :param names: Names of the compared entities
            :param file_name: File name of the graph
            :param lower_is_better: Whether lower is better for the metric
            :return: Nothing
        """
        index = {name: i for i, name in enumerate(names)}

        data = np.full((len(names), len(names)), np.nan)
        p_values = np.full((len(names), len(names)), np.nan)
        significant = np.zeros((len(names), len(names)), dtype=bool)

        for row in results.to_dict("records"):
            i, j = index[row[f"Reference{self.entity}"]], index[row[f"Compared{self.entity}"]]

            data[i][j], p_values[i][j], significant[i][j] = row["MeanDifference"], row["AdjustedPValue"], \
                row["Significant"]

        # The best one on average is at the top; the ones without any comparison are at the end
        means = pd.DataFrame(data).mean(axis=1).fillna(np.inf if lower_is_better else -np.inf).to_numpy()
        order = np.argsort(means if lower_is_better else -means, kind="stable")

        data, p_values = data[np.ix_(order, order)], p_values[np.ix_(order, order)]
        significant = significant[np.ix_(order, order)]
        labels = [names[i] for i in order]

        annotation = [["" if np.isnan(data[i][j]) else
                       f"{data[i][j]:+.3f}\np " + ("< 0.001" if p_values[i][j] < .001 else f"= {p_values[i][j]:.3f}")
                       + self.stars(p_values[i][j])
                       for j in range(len(labels))] for i in range(len(labels))]

        draw_significance_heatmap(data, annotation, significant, labels, labels,
                                  self.get_path(os.path.join(self.directory, file_name)), f"Compared {self.entity}",
                                  f"Reference {self.entity}", reverse=lower_is_better)
