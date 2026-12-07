from typing import Any, Dict, List

import pandas as pd

from nenv import Bid, Session
from nenv.logger import AbstractLogger
from nenv.utils import LogRow, LogTable


class OfferDatasetLogger(AbstractLogger):
    """
        **Offer Dataset Logger (small example)**:
            It collects one row per offer (session, offering agent, time, round, utilities of both sides, distance to
            the Nash point, offer content, and the final outcome of the session) and writes them into a single
            *offer_dataset.parquet* file at the end of the tournament.

        **Note**: Only for **small** datasets: all rows are concatenated in memory at the end of the tournament. It is
        not recommended for large data - use the session logs instead (``log_format: Parquet``, one file per session,
        read file by file; see *references/data_and_formats.md*, "Large datasets"). It reads only the offers and the
        preferences; thus, it also works with *replay*.
    """
    rows: List[Dict[str, Any]]      #: Rows of the current session

    def before_session_start(self, session: Session) -> List[str]:
        self.rows = []

        return []  # No columns in the session/tournament logs

    def on_offer(self, agent: str, offer: Bid, time: float, session: Session) -> LogRow:
        point = session.bidSpace.get_bid_point(offer)

        self.rows.append({
            "AgentA": session.agentA.name,
            "AgentB": session.agentB.name,
            "Who": agent,
            "Round": session.round,
            "Time": time,
            "UtilityA": point.utility_a,
            "UtilityB": point.utility_b,
            "NashDistance": session.bidSpace.nash_distance(point),
            "BidContent": str(offer),  # As in the session log; preference.vectorize(offer) gives one-hot features
        })

        return {}

    def on_session_end(self, final_row: LogRow, session: Session) -> LogRow:
        result = final_row["TournamentResults"]

        for row in self.rows:  # Label every offer with the outcome of its session
            row["Result"] = result["Result"]
            row["FinalUtilityA"] = result["AgentAUtility"]
            row["FinalUtilityB"] = result["AgentBUtility"]

        self.save_session_data(session, self.rows)  # Works with parallel sessions

        return {}

    def on_tournament_end(self, tournament_logs: LogTable, agent_names: List[str], domain_names: List[str],
                          estimator_names: List[str]):
        frames = []

        for row in tournament_logs.to_data_frame("TournamentResults").to_dict("records"):
            data = self.load_session_data(row)

            if data:
                frame = pd.DataFrame(data)
                frame["DomainName"] = str(row["DomainName"])
                frame["SessionFile"] = row.get("FilePath")
                frames.append(frame)

        if frames:
            pd.concat(frames, ignore_index=True).to_parquet(self.get_path("offer_dataset.parquet"))
