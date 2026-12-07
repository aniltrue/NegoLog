import json
import os
from typing import Dict, List

from nenv import Session
from nenv.logger import AbstractLogger
from nenv.utils import LogRow, LogTable

from q_agent import QLearningAgent


class ExperienceLogger(AbstractLogger):
    """
        **Experience Logger (example)**:
            It collects the experiences of *QLearningAgent* in each session (visited state-action pairs and the final
            utility as the reward), logs the reward into the tournament log, and fits the Q-table via every-visit
            Monte Carlo updates (sample average of the returns) at the end of the tournament. It works with parallel
            sessions, since the episodes are passed via *save_session_data* / *load_session_data*.
    """

    def before_session_start(self, session: Session) -> List[str]:
        return ["RL"]

    def on_session_end(self, final_row: LogRow, session: Session) -> LogRow:
        episodes = []
        row = {}

        for side, agent in [("A", session.agentA), ("B", session.agentB)]:
            if not isinstance(agent, QLearningAgent):
                continue

            reward = final_row["TournamentResults"][f"Agent{side}Utility"]  # Sparse terminal reward

            episodes.append({"trajectory": agent.trajectory, "reward": reward})
            row[f"Agent{side}Reward"] = reward
            row[f"Agent{side}Steps"] = len(agent.trajectory)

        self.save_session_data(session, episodes)

        return {"RL": row}

    def on_tournament_end(self, tournament_logs: LogTable, agent_names: List[str], domain_names: List[str],
                          estimator_names: List[str]):
        path = QLearningAgent.q_table_path()
        q_table: Dict[str, Dict[str, List[float]]] = {}

        if os.path.isfile(path):
            with open(path, encoding="utf-8") as file:
                q_table = json.load(file)

        for row in tournament_logs.to_data_frame("TournamentResults").to_dict("records"):
            for episode in self.load_session_data(row) or []:
                for state, action in episode["trajectory"]:
                    entry = q_table.setdefault(state, {"q": [0.] * len(QLearningAgent.ACTIONS),
                                                       "n": [0] * len(QLearningAgent.ACTIONS)})

                    entry["n"][action] += 1
                    entry["q"][action] += (episode["reward"] - entry["q"][action]) / entry["n"][action]

        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)

        with open(path, "w", encoding="utf-8") as file:
            json.dump(q_table, file)
