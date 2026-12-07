import os
from typing import Dict, List

import numpy as np
import pandas as pd

from nenv import Bid, Session
from nenv.logger import AbstractLogger
from nenv.utils import LogRow, LogTable, draw_line


class ConcessionLogger(AbstractLogger):
    """
        **Concession Logger**:
            It measures how much each agent concedes, i.e., the utility it gives up compared to its own best offer so
            far, in its own preferences. It logs the concession of each offer into the session log, the final
            concession of both agents into the tournament log, and writes the mean final concession of each agent
            and its mean concession curve over the negotiation time at the end of the tournament.

        **Note**: It reads only the offers and the preferences; thus, it also works with *replay*.
    """
    n_bins: int = 10                                #: Number of time bins of the concession curve
    directory: str = "concession"                   #: Directory of the outputs
    best_utility: Dict[str, float]                  #: Utility of the best own offer of each side ('A' / 'B') so far
    concession: Dict[str, float]                    #: Concession of the last offer of each side

    def before_session_start(self, session: Session) -> List[str]:
        self.best_utility = {"A": 0., "B": 0.}
        self.concession = {"A": 0., "B": 0.}

        return ["Concession"]

    def on_offer(self, agent: str, offer: Bid, time: float, session: Session) -> LogRow:
        preference = session.agentA.preference if agent == "A" else session.agentB.preference
        utility = preference.get_utility(offer)

        self.best_utility[agent] = max(self.best_utility[agent], utility)
        self.concession[agent] = self.best_utility[agent] - utility

        return {"Concession": {"Concession": self.concession[agent]}}

    def on_session_end(self, final_row: LogRow, session: Session) -> LogRow:
        return {"Concession": {"ConcessionA": self.concession["A"], "ConcessionB": self.concession["B"]}}

    def on_tournament_end(self, tournament_logs: LogTable, agent_names: List[str], domain_names: List[str],
                          estimator_names: List[str]):
        if not os.path.exists(self.get_path(self.directory)):
            os.makedirs(self.get_path(self.directory))

        results = tournament_logs.to_data_frame("TournamentResults").to_dict("records")
        concessions = tournament_logs.to_data_frame("Concession").to_dict("records")  # Same row order

        final_concessions = {agent_name: [] for agent_name in agent_names}
        curves = {agent_name: [[] for _ in range(self.n_bins)] for agent_name in agent_names}

        for row, concession_row in zip(results, concessions):
            # Session log of this row for the concession curve
            offers = self.load_session_log(row).merge(["Session", "Concession"])
            offers = offers.loc[offers["Session.Action"].eq("Offer")]

            # An agent negotiates both as AgentA and as AgentB: Collect both sides
            for side in ["A", "B"]:
                agent_name = row[f"Agent{side}"]
                agent_offers = offers.loc[offers["Session.Who"].eq(side)]
                bins = np.minimum((agent_offers["Session.Time"] * self.n_bins).astype(int), self.n_bins - 1)

                final_concessions[agent_name].append(concession_row[f"Concession{side}"])

                for time_bin, concession in zip(bins, agent_offers["Concession.Concession"]):
                    curves[agent_name][time_bin].append(concession)

        summary = pd.DataFrame([{"AgentName": agent_name,
                                 "Avg.Concession": np.mean(values) if len(values) > 0 else np.nan,
                                 "Std.Concession": np.std(values) if len(values) > 0 else np.nan,
                                 "Count": len(values)}
                                for agent_name, values in final_concessions.items()])

        summary.to_excel(self.get_path(os.path.join(self.directory, "concession_summary.xlsx")),
                         sheet_name="Concession", index=False)

        draw_line({agent_name: [np.mean(values) if len(values) > 0 else np.nan for values in curve]
                   for agent_name, curve in curves.items()},
                  self.get_path(os.path.join(self.directory, "concession_curve")), "Time Bin", "Concession")
