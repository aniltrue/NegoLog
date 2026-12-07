from nenv.logger.AbstractLogger import AbstractLogger, Bid, Session, LogRow
from nenv.utils.Move import *
import pandas as pd
from typing import Any, Dict


class MoveAnalyzeLogger(AbstractLogger):
    """
        MoveAnalyzeLogger analyzes the moves of each agent at the end of each negotiation session: Behavior
        Sensitivity, Awareness and Move Correlation.

        These analyses are listed below:

        - Behavior Sensitivity
        - Awareness
        - Move Correlation
    """
    def on_offer(self, agent: str, offer: Bid, time: float, session: Session) -> LogRow:
        return {"Session": {"Move": self._get_move(session, agent)}}

    def on_session_end(self, final_row: LogRow, session: Session) -> LogRow:
        row = {}

        session_log = session.session_log.to_data_frame("Session").reindex(columns=["Who", "Action", "Move"])

        if not session_log["Action"].eq("Offer").any():
            return {"MoveAnalyze": {}}

        movement_analyse_a = self.analyze_moves("A", session_log)
        movement_analyse_b = self.analyze_moves("B", session_log)

        for key, value in movement_analyse_a.items():
            row["%sA" % key] = value

        for key, value in movement_analyse_b.items():
            row["%sB" % key] = value

        return {"MoveAnalyze": row}

    def analyze_moves(self, agent: str, session_log: pd.DataFrame) -> Dict[str, Any]:
        opponent = "A" if agent == "B" else "B"

        # Terminal rows have no movement; a zero-offer end has no Move column.
        offers = session_log.loc[session_log["Action"].eq("Offer")
                                 & session_log["Move"].notna()
                                 & session_log["Move"].ne("-")]
        move_self = offers.loc[offers["Who"].eq(agent), "Move"].to_list()
        move_opp = offers.loc[offers["Who"].eq(opponent), "Move"].to_list()

        analyze = {
            "BehaviorSensitivity": calculate_behavior_sensitivity(move_self),
            "Awareness": calculate_awareness(move_self, move_opp),
            "MoveCorrelation": calculate_move_correlation(move_self, move_opp)
        }

        analyze.update(get_move_distribution(move_self))

        return analyze

    def _get_move(self, session: Session, agent_no: str) -> str:
        if len(session.action_history) < 3:
            return "-"

        if agent_no == "A":
            offered_utility = session.agentA.preference.get_utility(session.action_history[-1].bid)
            prev_offered_utility = session.agentA.preference.get_utility(session.action_history[-3].bid)

            opponent_utility = session.agentB.preference.get_utility(session.action_history[-1].bid)
            prev_opponent_utility = session.agentB.preference.get_utility(session.action_history[-3].bid)
        else:
            offered_utility = session.agentB.preference.get_utility(session.action_history[-1].bid)
            prev_offered_utility = session.agentB.preference.get_utility(session.action_history[-3].bid)

            opponent_utility = session.agentA.preference.get_utility(session.action_history[-1].bid)
            prev_opponent_utility = session.agentA.preference.get_utility(session.action_history[-3].bid)

        return get_move(prev_offered_utility, offered_utility, prev_opponent_utility, opponent_utility)
