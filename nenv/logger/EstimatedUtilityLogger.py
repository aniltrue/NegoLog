import pandas as pd
from nenv.logger.AbstractLogger import AbstractLogger, Bid, LogRow, Session, LogTable
from nenv.utils.Move import *
import os


class EstimatedUtilityLogger(AbstractLogger):
    """
        *EstimatedUtilityLogger* logs the estimated opponent utility, product score and social welfare of each offer
        via the Estimators of the agents.

        The logged information is listed below:

        - Estimated Opponent Utility.
        - Estimated Product Score
        - Estimated Social Welfare

        **Note**: It iterates over all *Estimators* of all agents to extract the necessary log.
    """

    def on_offer(self, agent: str, offer: Bid, time: float, session: Session) -> LogRow:
        row = {}

        for estimator_id in range(len(session.agentA.estimators)):
            agentA_utility = session.agentA.preference.get_utility(offer)
            agentB_utility = session.agentB.preference.get_utility(offer)

            estimated_agentA_utility = session.agentB.estimators[estimator_id].preference.get_utility(offer)
            estimated_agentB_utility = session.agentA.estimators[estimator_id].preference.get_utility(offer)

            log = {
                "EstimatedAgentAUtility": estimated_agentA_utility,
                "EstimatedAgentBUtility": estimated_agentB_utility,
                "AgentAEstimatedProductScore": agentA_utility * estimated_agentB_utility,
                "AgentBEstimatedProductScore": agentB_utility * estimated_agentA_utility,
                "AgentAEstimatedSocialWelfare": agentA_utility + estimated_agentB_utility,
                "AgentBEstimatedSocialWelfare": agentB_utility + estimated_agentA_utility,
            }

            row[session.agentA.estimators[estimator_id].name] = log

        return row

    def on_agreement(self, agent: str, offer: Bid, time: float, session: Session) -> LogRow:
        row = {}

        for estimator_id in range(len(session.agentA.estimators)):
            agentA_utility = session.agentA.preference.get_utility(offer)
            agentB_utility = session.agentB.preference.get_utility(offer)

            estimated_agentA_utility = session.agentB.estimators[estimator_id].preference.get_utility(offer)
            estimated_agentB_utility = session.agentA.estimators[estimator_id].preference.get_utility(offer)

            log = {
                "EstimatedAgentAUtility": estimated_agentA_utility,
                "EstimatedAgentBUtility": estimated_agentB_utility,
                "AgentAEstimatedProductScore": agentA_utility * estimated_agentB_utility,
                "AgentBEstimatedProductScore": agentB_utility * estimated_agentA_utility,
                "AgentAEstimatedSocialWelfare": agentA_utility + estimated_agentB_utility,
                "AgentBEstimatedSocialWelfare": agentB_utility + estimated_agentA_utility,
            }

            row[session.agentA.estimators[estimator_id].name] = log

        return row

    def on_failure(self, time: float, session: Session) -> LogRow:
        # The reservation bid is the outcome as if it was accepted
        if session.reservation_bid is not None:
            return self.on_agreement("-", session.reservation_bid, time, session)

        row = {}

        for estimator_id in range(len(session.agentA.estimators)):
            log = {
                "AgentAEstimatedProductScore": 0,
                "AgentAEstimatedSocialWelfare": session.agentA.preference.reservation_value
            }

            log.update({
                "AgentBEstimatedProductScore": 0,
                "AgentBEstimatedSocialWelfare": session.agentB.preference.reservation_value
            })

            row[session.agentA.estimators[estimator_id].name] = log

        return row

    def on_tournament_end(self, tournament_logs: LogTable, agent_names: List[str], domain_names: List[str], estimator_names: List[str]):
        if len(estimator_names) == 0:
            return

        if not os.path.exists(self.get_path("opponent model/")):
            os.makedirs(self.get_path("opponent model/"))

        self.extract_estimator_names(estimator_names)

    def extract_estimator_names(self, names: List[str]):
        pd.DataFrame(names).to_excel(self.get_path("opponent model/estimator_names.xlsx"), sheet_name="EstimatorNames")
