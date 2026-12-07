import os

import numpy as np

from nenv.BidSpace import BidSpace, BidPoint
from nenv.logger.AbstractLogger import AbstractLogger, Session, Bid, LogRow
from typing import List, Optional, Tuple

from nenv.utils.LogTable import LogTable


class EstimatedParetoLogger(AbstractLogger):
    """
        *EstimatedParetoLogger* evaluates the Pareto frontier estimation performance of the opponent models as a binary
        classification task (i.e., whether a bid is on the Pareto frontier).

        **Note**: It iterates over all *Estimators* of all agents to extract the necessary log.

        **Note**: This logger increases the computational time due to the expensive process of the pareto estimation.
    """

    real_pareto: Optional[List[BidPoint]]

    def before_session_start(self, session: Session) -> List[str]:
        if len(session.agentA.estimators) == 0:
            return []

        self.real_pareto = BidSpace(session.agentA.preference, session.agentB.preference).pareto

        return []

    def on_offer(self, agent: str, offer: Bid, time: float, session: Session) -> LogRow:
        if len(session.agentA.estimators) == 0:
            return {}

        row = {}

        for estimator_id in range(len(session.agentA.estimators)):
            bid_space_a = BidSpace(session.agentA.preference, session.agentA.estimators[estimator_id].preference)
            bid_space_b = BidSpace(session.agentB.estimators[estimator_id].preference, session.agentB.preference)

            precision_a, recall_a, f1_a = self.calculate_error(bid_space_a.pareto)
            precision_b, recall_b, f1_b = self.calculate_error(bid_space_b.pareto)

            row[session.agentA.estimators[estimator_id].name] = {
                "AgentAEstimatedParetoPrecision": precision_a,
                "AgentAEstimatedParetoRecall": recall_a,
                "AgentAEstimatedParetoF1": f1_a,
                "AgentBEstimatedParetoPrecision": precision_b,
                "AgentBEstimatedParetoRecall": recall_b,
                "AgentBEstimatedParetoF1": f1_b,
                "AgentAEstimatedOpposition": bid_space_a.calculate_opposition(),
                "AgentBEstimatedOpposition": bid_space_b.calculate_opposition(),
                "AgentAEstimatedBalanceScore": bid_space_a.calculate_balance_score(),
                "AgentBEstimatedBalanceScore": bid_space_b.calculate_balance_score(),
            }

        return row

    def on_session_end(self, final_row: LogRow, session: Session) -> LogRow:
        row = {}

        for estimator in session.agentA.estimators:
            estimator_results = session.session_log.to_data_frame(estimator.name)
            # Other loggers share this namespace. Undefined rank correlations must
            # not discard otherwise valid frontier measurements.
            columns = ["AgentAEstimatedParetoPrecision", "AgentAEstimatedParetoRecall", "AgentAEstimatedParetoF1",
                       "AgentBEstimatedParetoPrecision", "AgentBEstimatedParetoRecall", "AgentBEstimatedParetoF1",
                       "AgentAEstimatedOpposition", "AgentBEstimatedOpposition",
                       "AgentAEstimatedBalanceScore", "AgentBEstimatedBalanceScore"]

            estimator_results = estimator_results.reindex(columns=columns).dropna()

            precision_a, recall_a, f1_a, precision_b, recall_b, f1_b, opposition_a, opposition_b, balance_a, balance_b = \
                [np.mean(estimator_results[column].to_list()) if len(estimator_results) > 0 else 0.
                 for column in columns]

            # Only the combined (i.e., average of AgentA and AgentB) results are logged into the tournament logs.
            row[estimator.name] = {
                "EstimatedParetoPrecision": (precision_a + precision_b) / 2.,
                "EstimatedParetoRecall": (recall_a + recall_b) / 2.,
                "EstimatedParetoF1": (f1_a + f1_b) / 2.,
                "EstimatedOpposition": (opposition_a + opposition_b) / 2.,
                "EstimatedBalanceScore": (balance_a + balance_b) / 2.,
            }

        return row

    def on_tournament_end(self, tournament_logs: LogTable, agent_names: List[str], domain_names: List[str],
                          estimator_names: List[str]):
        if len(estimator_names) == 0:
            return

        if not os.path.exists(self.get_path("opponent model/")):
            os.makedirs(self.get_path("opponent model/"))

        with open(self.get_path("opponent model/pareto_estimation_results.csv"), "w") as f:
            f.write("Name;Precision;Recall;F1;Opposition;BalanceScore;\n")
            for estimator_name in estimator_names:
                results = tournament_logs.to_data_frame(estimator_name)

                precision, recall, f1, opposition, balance = [
                    results[column].to_numpy(dtype=float).mean() for column in
                    ["EstimatedParetoPrecision", "EstimatedParetoRecall", "EstimatedParetoF1", "EstimatedOpposition",
                     "EstimatedBalanceScore"]]

                f.write(f"{estimator_name};{precision};{recall};{f1};{opposition};{balance};\n")

    def calculate_error(self, estimated_pareto: List[BidPoint]) -> Tuple[float, float, float]:
        tp, fp, fn = 0., 0., 0.

        for bid_point in estimated_pareto:
            if bid_point in self.real_pareto:
                tp += 1.
            else:
                fp += 1.

        for bid_point in self.real_pareto:
            if bid_point not in estimated_pareto:
                fn += 1.

        # Empty predictions/frontiers and disjoint sets have zero scores.
        precision = tp / (tp + fp) if tp + fp else 0.
        recall = tp / (tp + fn) if tp + fn else 0.
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.

        return precision, recall, f1
