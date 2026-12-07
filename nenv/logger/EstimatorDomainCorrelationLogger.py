from nenv.logger.DomainCorrelationLogger import DomainCorrelationLogger
from nenv.logger.EstimatorStatisticalTestLogger import EstimatorStatisticalTestLogger


class EstimatorDomainCorrelationLogger(DomainCorrelationLogger, EstimatorStatisticalTestLogger):
    """
        EstimatorDomainCorrelationLogger analyzes whether the performance of the opponent models depends on the domain
        characteristics. For each opponent model, the Spearman correlation between each final metric (i.e., RMSE,
        Spearman, Kendall-Tau, Pearson and SMAPE if it is logged) and each domain characteristic (i.e., domain size,
        number of issues, opposition and absolute balance score) is tested via the permutation test with the Holm
        correction, as in *DomainCorrelationLogger*.

        **Unit of analysis**: The final metric of an opponent model is averaged in each domain (i.e., over the sessions
        and repetitions), and the correlation is calculated over the domains. *All Models* is the average of all
        opponent models in each domain.

        **Holm correction**: The four characteristics of an opponent model and a metric (i.e., a row of the heatmaps)
        are adjusted together, as in *DomainCorrelationLogger*.

        **Outputs** (in *opponent model/domain_correlations/*):
            - **Heatmaps**: For each metric, the correlation of each opponent model (row) with each domain
              characteristic (column), with the adjusted p-value below. The significant correlations are bold. Blue
              means the metric gets better as the characteristic increases (e.g., a negative correlation for RMSE).
              The stars of the adjusted p-values are as in *StatisticalTestLogger*.
            - **domain_correlations.xlsx**: All correlations with the number of domains, p-value, adjusted p-value
              and stars.

        **Note**: It requires *EstimatorOnlyFinalMetricLogger* or *EstimatorMetricLogger* for the final metrics of
        the opponent models.
    """
    # The analysis of DomainCorrelationLogger on the opponent models and final metrics of
    # EstimatorStatisticalTestLogger (i.e., metrics, entity, names, instances and dependencies)
    directory: str = "opponent model/domain_correlations"     #: Directory of the outputs
