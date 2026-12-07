from nenv.logger.AbstractLogger import LogTable
from nenv.logger.StatisticalTestLogger import StatisticalTestLogger
from nenv.utils.tournament_graphs import draw_significance_heatmap
from nenv.BidSpace import BidSpace
from nenv.Preference import domain_loader
from typing import List, Tuple
from scipy.stats import rankdata
import itertools
import math
import numpy as np
import pandas as pd
import os


class DomainCorrelationLogger(StatisticalTestLogger):
    """
        DomainCorrelationLogger analyzes whether the performance of the agents depends on the domain characteristics.
        For each agent, the Spearman correlation between each metric (as in *StatisticalTestLogger*) and each domain
        characteristic (i.e., domain size, number of issues, opposition and absolute balance score) is tested via the
        permutation test [PhipsonSmyth2010]_ with the Holm correction.

        **Unit of analysis**: The domain characteristics vary only between the domains. Therefore, the metric of an
        agent is averaged in each domain (i.e., over its opponents, sides and repetitions), and the correlation is
        calculated over the domains. Correlating the sessions directly would count the sessions of the same domain as
        independent observations, and underestimate the p-values. *All Agents* is the average of all agents in each
        domain.

        **Why Spearman**: It measures any monotonic relationship, not only a linear one, via the ranks. Thus, it is
        robust to the skewed characteristics (e.g., the domain size from hundreds to thousands of bids) and the
        outliers. The tied values (e.g., the domains with the same profiles but different reservation values) get
        their average ranks.

        **Permutation test**: The p-value is the ratio of the permutations of the domains whose absolute correlation is
        at least the observed one. If the number of permutations is at most *n_permutations*, all of them are evaluated
        (i.e., exact test). Otherwise, *n_permutations* random permutations are evaluated, and the p-value is
        *(count + 1) / (n_permutations + 1)*, which is never zero [PhipsonSmyth2010]_. Unlike the asymptotic p-value,
        it is valid for a small number of domains.

        **Holm correction**: As in *StatisticalTestLogger*, each metric is a separate question (e.g., *does the
        utility of the agent depend on the domain?*). The four characteristics of an agent and a metric (i.e., a row of
        the heatmaps) are adjusted together via the Holm correction, since any of them could be reported as the
        answer of that question.

        **Domain selection**: The correlations are marginal. If the domain characteristics are correlated with each
        other (e.g., larger domains with higher opposition), their effects cannot be separated. Thus, select the
        domains with balanced characteristics (e.g., a domain bundle).

        **Outputs** (in *domain_correlations/*):
            - **Heatmaps**: For each metric, the correlation of each agent (row) with each domain characteristic
              (column), with the adjusted p-value below. The significant correlations are bold. Blue means the metric
              gets better as the characteristic increases. The stars of the adjusted p-values are as in
              *StatisticalTestLogger*.
            - **domain_correlations.xlsx**: All correlations with the number of domains, p-value, adjusted p-value
              and stars.

        **Note**: It requires *BidSpaceLogger* for the Nash distances. The domain characteristics are read from
        *domains.xlsx* in the result directory; they are calculated for the domains which are not in it.

        .. [PhipsonSmyth2010] Phipson, B., Smyth, G. K. (2010). Permutation p-values should never be zero: Calculating exact p-values when permutations are randomly drawn. Statistical Applications in Genetics and Molecular Biology, 9(1), Article 39. <https://doi.org/10.2202/1544-6115.1585>
    """
    n_permutations: int = 10000                 #: Max. number of permutations for each correlation
    min_levels: int = 3                         #: Min. number of domains to test a correlation
    characteristics: List[Tuple[str, str]] = [
        ("Size", "Domain Size"),
        ("NumberOfIssue", "Number of Issues"),
        ("Opposition", "Opposition"),
        ("AbsBalanceScore", "Abs. Balance Score")
    ]                                           #: Column in *domains.xlsx* and its label
    directory: str = "domain_correlations"      #: Directory of the outputs

    def on_tournament_end(self, tournament_logs: LogTable, agent_names: List[str], domain_names: List[str],
                          estimator_names: List[str]):
        names = self.get_names(agent_names, estimator_names)

        if len(names) == 0 or "TournamentResults" not in tournament_logs or len(tournament_logs) == 0:
            return

        if not os.path.exists(self.get_path(self.directory)):
            os.makedirs(self.get_path(self.directory))

        instances = self.get_instances(tournament_logs, names)
        metrics = [metric for metric in self.metrics if metric[0] in instances.columns]  # Only the logged metrics
        level = instances.index.names[0]  # Agent or Model
        all_name = f"All {self.entity}s"

        # Mean of each one in each domain, and of all of them
        means = instances.groupby([level, "DomainName"]).mean()
        all_means = instances.groupby("DomainName").mean()
        all_means.index = pd.MultiIndex.from_product([[all_name], all_means.index], names=[level, "DomainName"])
        means = pd.concat([all_means, means])

        names = [all_name] + [name for name in names if name in means.index.get_level_values(level)]

        characteristics = self.get_characteristics(list(all_means.index.get_level_values("DomainName")))

        rows = []

        for name in names:
            for metric, _, _ in metrics:
                for characteristic, label in self.characteristics:
                    # Only the domains with both the metric and the characteristic
                    paired = pd.concat([means.loc[name, metric], characteristics[characteristic]], axis=1,
                                       join="inner").dropna()

                    correlation, p_value = self.correlate(paired.iloc[:, 0].to_numpy(dtype=float),
                                                          paired.iloc[:, 1].to_numpy(dtype=float))

                    rows.append({"Metric": metric, self.entity: name, "Characteristic": label,
                                 "Domains": len(paired), "Spearman": correlation, "PValue": p_value})

        results = pd.DataFrame(rows, columns=["Metric", self.entity, "Characteristic", "Domains", "Spearman",
                                              "PValue"])

        # Holm correction for the characteristics of each agent (or model) and metric
        results["AdjustedPValue"] = results.groupby(["Metric", self.entity])["PValue"].transform(self.adjust)
        results["Stars"] = results["AdjustedPValue"].map(self.stars)
        results["Significant"] = results["AdjustedPValue"] < self.alpha  # Untested correlations (NaN) are not significant

        results.to_excel(self.get_path(os.path.join(self.directory, "domain_correlations.xlsx")),
                         sheet_name="Correlations", index=False)

        for metric, file_name, lower_is_better in metrics:
            self.draw(results.loc[results["Metric"] == metric], names, file_name, lower_is_better)

    def get_characteristics(self, domain_names: List[str]) -> pd.DataFrame:
        """
            This method provides the characteristics of the domains from *domains.xlsx* in the result directory. The
            characteristics of the domains which are not in it are calculated from their profiles.

            :param domain_names: List of domain names
            :return: Characteristics indexed by the domain names
        """
        columns = [characteristic for characteristic, _ in self.characteristics]

        if os.path.isfile(self.get_path("domains.xlsx")):
            characteristics = pd.read_excel(self.get_path("domains.xlsx"), sheet_name="domains",
                                            dtype={"DomainName": str}).set_index("DomainName")
        else:
            characteristics = pd.DataFrame(columns=columns)

        characteristics = characteristics.reindex(index=domain_names, columns=columns).astype(float)

        for domain_name in characteristics.index[characteristics.isna().any(axis=1)]:
            preference_a, preference_b = domain_loader(domain_name)
            bid_space = BidSpace(preference_a, preference_b)

            characteristics.loc[domain_name] = [len(preference_a.bids), len(preference_a.issues),
                                                bid_space.calculate_opposition(),
                                                abs(bid_space.calculate_balance_score())]

        return characteristics

    def correlate(self, x: np.ndarray, y: np.ndarray) -> Tuple[float, float]:
        """
            This method calculates the Spearman correlation and its two-sided p-value via the permutation test.

            :param x: Metric of each domain
            :param y: Characteristic of each domain
            :return: Spearman correlation and p-value. *NaN* if it cannot be tested (e.g., a constant metric).
        """
        if len(x) < self.min_levels:  # Not enough domains
            return np.nan, np.nan

        # Spearman correlation is the Pearson correlation of the ranks; the tied values get their average ranks
        rank_x = rankdata(x) - (len(x) + 1.) / 2.
        rank_y = rankdata(y) - (len(y) + 1.) / 2.
        norm = float(np.linalg.norm(rank_x) * np.linalg.norm(rank_y))

        if norm == 0.:  # Constant metric or characteristic
            return np.nan, np.nan

        correlation = float(rank_x @ rank_y / norm)

        if math.factorial(len(x)) <= self.n_permutations:  # Exact test via all permutations
            permutations = np.array(list(itertools.permutations(range(len(x)))))
            extreme = np.sum(np.abs(rank_x[permutations] @ rank_y / norm) >= abs(correlation) - 1e-12)

            return correlation, float(extreme / len(permutations))

        rng = np.random.default_rng(self.seed)
        permutations = rng.permuted(np.tile(np.arange(len(x)), (self.n_permutations, 1)), axis=1)
        extreme = np.sum(np.abs(rank_x[permutations] @ rank_y / norm) >= abs(correlation) - 1e-12)

        return correlation, float((extreme + 1.) / (self.n_permutations + 1.))

    def draw(self, results: pd.DataFrame, names: List[str], file_name: str, lower_is_better: bool):
        """
            This method draws the heatmap of the correlations of a metric.

            :param results: Correlations of the metric
            :param names: Names of the agents (or models), including *All Agents* (or *All Models*)
            :param file_name: File name of the graph
            :param lower_is_better: Whether lower is better for the metric
            :return: Nothing
        """
        labels = [label for _, label in self.characteristics]

        data = np.full((len(names), len(labels)), np.nan)
        p_values = np.full((len(names), len(labels)), np.nan)
        significant = np.zeros((len(names), len(labels)), dtype=bool)

        for row in results.to_dict("records"):
            i, j = names.index(row[self.entity]), labels.index(row["Characteristic"])

            data[i][j], p_values[i][j], significant[i][j] = row["Spearman"], row["AdjustedPValue"], row["Significant"]

        annotation = [["" if np.isnan(data[i][j]) else
                       f"{data[i][j]:+.2f}\np " + ("< 0.001" if p_values[i][j] < .001 else f"= {p_values[i][j]:.3f}")
                       + self.stars(p_values[i][j])
                       for j in range(len(labels))] for i in range(len(names))]

        draw_significance_heatmap(data, annotation, significant, labels, names,
                                  self.get_path(os.path.join(self.directory, file_name)), "Domain Characteristic",
                                  self.entity, reverse=lower_is_better, limit=1.)
