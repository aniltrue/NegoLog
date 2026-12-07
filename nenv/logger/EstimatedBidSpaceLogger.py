import numpy as np
from nenv.logger.AbstractLogger import AbstractLogger, Bid, Session, LogRow
from nenv.BidSpace import BidSpace, BidPoint


class EstimatedBidSpaceLogger(AbstractLogger):
    """
        EstimatedBidSpaceLogger logs the distances from the Kalai and Nash points in the estimated bid space.
        It iterates over all provided Estimators of the agents to generate the estimated bid space.
        Then, it logs the estimated Kalai and Nash distances for each Estimator of each agent.
    """

    def on_offer(self, agent: str, offer: Bid, time: float, session: Session) -> LogRow:
        row = {}

        for estimator_id in range(len(session.agentA.estimators)):
            estimated_bid_space_A = BidSpace(session.agentA.preference, session.agentA.estimators[estimator_id].preference)
            estimated_bid_space_B = BidSpace(session.agentB.estimators[estimator_id].preference, session.agentB.preference)

            agentA_utility = session.agentA.preference.get_utility(offer)
            agentB_utility = session.agentB.preference.get_utility(offer)

            # agentA.estimators: AgentA's estimation of AgentB's preference (and vice versa)
            estimated_agentB_utility = session.agentA.estimators[estimator_id].preference.get_utility(offer)
            estimated_agentA_utility = session.agentB.estimators[estimator_id].preference.get_utility(offer)

            log = {
                "AgentAEstimatedNashDistance": estimated_bid_space_A.nash_distance(
                    BidPoint(offer, agentA_utility, estimated_agentB_utility)),
                "AgentBEstimatedNashDistance": estimated_bid_space_B.nash_distance(
                    BidPoint(offer, estimated_agentA_utility, agentB_utility)),
                "AgentAEstimatedKalaiDistance": estimated_bid_space_A.kalai_distance(
                    BidPoint(offer, agentA_utility, estimated_agentB_utility)),
                "AgentBEstimatedKalaiDistance": estimated_bid_space_B.kalai_distance(
                    BidPoint(offer, estimated_agentA_utility, agentB_utility)),
            }

            row[session.agentA.estimators[estimator_id].name] = log

        return row

    def on_session_end(self, final_row: LogRow, session: Session) -> LogRow:
        row = {}

        for estimator in session.agentA.estimators:
            estimator_results = session.session_log.to_data_frame(estimator.name)
            # Other loggers share this namespace. Filter only our own measurements.
            estimator_results = estimator_results.reindex(
                columns=["AgentAEstimatedNashDistance", "AgentBEstimatedNashDistance",
                         "AgentAEstimatedKalaiDistance", "AgentBEstimatedKalaiDistance"]
            ).dropna()

            nash_distance_a, nash_distance_b, kalai_distance_a, kalai_distance_b =                 [np.mean(estimator_results[column].to_list()) if len(estimator_results) > 0 else 0.
                 for column in ["AgentAEstimatedNashDistance", "AgentBEstimatedNashDistance",
                                "AgentAEstimatedKalaiDistance", "AgentBEstimatedKalaiDistance"]]

            # Only the combined (i.e., average of AgentA and AgentB) results are logged into the tournament logs.
            log = {
                "EstimatedNashDistance": (nash_distance_a + nash_distance_b) / 2.,
                "EstimatedKalaiDistance": (kalai_distance_a + kalai_distance_b) / 2.,
            }

            row[estimator.name] = log

        return row
