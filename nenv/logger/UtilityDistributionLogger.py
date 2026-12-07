import warnings
from nenv.Preference import domain_loader
from nenv.BidSpace import BidSpace, BidPoint
from nenv.logger.AbstractLogger import AbstractLogger, Session, LogRow, LogTable
from nenv.utils.tournament_graphs import plt, MATPLOTLIB_STYLE, PNG_DPI, SURFACE_COLOR, TEXT_PRIMARY, \
    TEXT_SECONDARY, series_style
from typing import List, Optional, Tuple
from matplotlib.colors import to_rgba
import numpy as np
import pandas as pd
import os


class UtilityDistributionLogger(AbstractLogger):
    """
        UtilityDistributionLogger logs the offered utility distribution and draws it.
    """
    def on_session_end(self, final_row: LogRow, session: Session) -> LogRow:
        offers = session.session_log.to_data_frame("Session").reindex(
            columns=["Who", "Action", "AgentAUtility", "AgentBUtility"])
        offers = offers.loc[offers["Action"].eq("Offer")]

        # Utility values of the offers of each agent, and the opponent utility values of these offers
        values = {
            ("A", ""): offers.loc[offers["Who"].eq("A"), "AgentAUtility"].to_numpy(dtype=float),
            ("B", ""): offers.loc[offers["Who"].ne("A"), "AgentBUtility"].to_numpy(dtype=float),
            ("A", "Opponent"): offers.loc[offers["Who"].eq("A"), "AgentBUtility"].to_numpy(dtype=float),
            ("B", "Opponent"): offers.loc[offers["Who"].ne("A"), "AgentAUtility"].to_numpy(dtype=float),
        }

        row = {}

        for statistic, function in [("Mean", np.mean), ("Std", np.std), ("Max", np.max), ("Min", np.min)]:
            for (agent, opponent), utilities in values.items():
                row[f"Agent{agent}{statistic}{opponent}Utility"] = float(function(utilities)) if len(utilities) > 0 \
                    else 0.

        return {"UtilityDist": row}

    def on_tournament_end(self, tournament_logs: LogTable, agent_names: List[str], domain_names: List[str],
                          estimator_names: List[str]):

        self.draw_agent_opponent_utility(tournament_logs, agent_names, self.log_dir, False)

        if not os.path.exists(self.get_path("domains/")):
            os.makedirs(self.get_path("domains/"))

        for domain in domain_names:
            domain_name = "Domain%s" % domain
            domain_dir = self.get_path("domains/%s/" % domain_name)

            if not os.path.exists(domain_dir):
                os.makedirs(domain_dir)

            self.draw_agent_opponent_utility(tournament_logs, agent_names, domain_dir, True, domain)

    def draw_agent_opponent_utility(self, tournament_logs: LogTable, agent_names: List[str], directory: str,
                                    draw_pareto: bool, target_domain_id: Optional[str] = None):
        csv_infos = []
        points = []

        logs = tournament_logs.merge(["TournamentResults", "UtilityDist"])

        if target_domain_id is not None:
            logs = logs.loc[logs["TournamentResults.DomainName"].astype(str) == str(target_domain_id)]

        # Each session gives a row for both AgentA and AgentB
        columns = ["MeanUtility", "MeanOpponentUtility", "MinUtility", "MinOpponentUtility", "MaxUtility",
                   "MaxOpponentUtility"]

        agent_logs = pd.concat([
            pd.DataFrame({"AgentName": logs[f"TournamentResults.Agent{agent}"],
                          **{column: logs[f"UtilityDist.Agent{agent}{column}"] for column in columns}})
            for agent in "AB"])

        utilities = agent_logs.groupby("AgentName").agg(
            MeanUtility=("MeanUtility", "mean"), MeanOpponentUtility=("MeanOpponentUtility", "mean"),
            MinUtility=("MinUtility", "min"), MinOpponentUtility=("MinOpponentUtility", "min"),
            MaxUtility=("MaxUtility", "max"), MaxOpponentUtility=("MaxOpponentUtility", "max"))

        for agent_name in agent_names:
            if agent_name not in utilities.index:  # The agent has no session in the domain
                continue

            utility = utilities.loc[agent_name]

            x = utility["MeanOpponentUtility"]
            y = utility["MeanUtility"]
            x_err = [[abs(x - utility["MinOpponentUtility"])], [abs(utility["MaxOpponentUtility"] - x)]]
            y_err = [[abs(y - utility["MinUtility"])], [abs(utility["MaxUtility"] - y)]]

            csv_infos.append({
                "AgentName": agent_name,
                "OpponentMeanUtility": x,
                "AgentMeanUtility": y,
                "OpponentMinUtility": x_err[0][0],
                "AgentMinUtility": y_err[0][0],
                "OpponentMaxUtility": x_err[1][0],
                "AgentMaxUtility": y_err[1][0],
            })

            points.append((agent_name, x, y, x_err, y_err))

        self.draw_utility_distribution(points, directory,
                                       self.get_pareto_nash_kalai(target_domain_id) if draw_pareto else None)

        # To CSV
        with open(os.path.join(directory, "utility_distribution.csv"), "w") as f:
            f.write("AgentName;OpponentMeanUtility;AgentMeanUtility;OpponentMinUtility;AgentMinUtility;" +
                    "OpponentMaxUtility;AgentMaxUtility;\n")

            for info_row in csv_infos:
                f.write(str(info_row["AgentName"]) + ";")
                f.write(str(info_row["OpponentMeanUtility"]) + ";")
                f.write(str(info_row["AgentMeanUtility"]) + ";")
                f.write(str(info_row["OpponentMinUtility"]) + ";")
                f.write(str(info_row["AgentMinUtility"]) + ";")
                f.write(str(info_row["OpponentMaxUtility"]) + ";")
                f.write(str(info_row["AgentMaxUtility"]) + ";\n")

    @staticmethod
    def draw_utility_distribution(points: List[Tuple[str, float, float, List[List[float]], List[List[float]]]],
                                  directory: str,
                                  pareto_nash_kalai: Optional[Tuple[np.ndarray, BidPoint, BidPoint]] = None):
        """
            Draw the mean utility of each agent against the mean utility of its opponents, with min-max ranges as
            error bars. The Pareto frontier, Nash and Kalai points are drawn if *pareto_nash_kalai* is provided.
        """
        with plt.rc_context(MATPLOTLIB_STYLE):
            fig, ax = plt.subplots(figsize=(11, 7))

            for i, (agent_name, x, y, x_err, y_err) in enumerate(points):
                color, marker_index = series_style(i)

                # Faded min-max ranges keep the mean markers readable when many agents overlap
                ax.errorbar(x, y, xerr=np.array(x_err), yerr=np.array(y_err), label=agent_name, color=color,
                            ecolor=to_rgba(color, 0.45), linestyle="none", marker=["o", "s", "D", "^"][marker_index],
                            markersize=8, markeredgecolor=SURFACE_COLOR, markeredgewidth=1.5, elinewidth=1.2,
                            capsize=3, zorder=3)

            if pareto_nash_kalai is not None:
                pareto, nash_point, kalai_point = pareto_nash_kalai

                ax.plot(pareto[:, 0], pareto[:, 1], color=TEXT_SECONDARY, linewidth=1.2, marker=".", markersize=4,
                        label="Pareto", zorder=2)
                ax.scatter(nash_point.utility_a, nash_point.utility_b, color=TEXT_PRIMARY, marker="*", s=180,
                           edgecolors=SURFACE_COLOR, linewidths=1.5, label="Nash", zorder=4)
                ax.scatter(kalai_point.utility_a, kalai_point.utility_b, color=TEXT_PRIMARY, marker="P", s=110,
                           edgecolors=SURFACE_COLOR, linewidths=1.5, label="Kalai", zorder=4)

            ax.grid(True)
            ax.set_axisbelow(True)
            ax.tick_params(length=0, pad=6)

            ax.set_xlabel("Opponent Utility")
            ax.set_ylabel("Agent Utility")
            ax.set_title("Utility Distribution")

            # Legend next to the plot, so that it never hides the points
            ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1.), borderaxespad=0., ncol=1 if len(points) <= 25 else 2)

            fig.tight_layout()

            drawing_format = os.getenv('DRAWING_FORMAT', "matplotlib-PNG")

            if drawing_format == "matplotlib-SVG":
                fig.savefig(os.path.join(directory, "utility_distribution.svg"))
            else:
                if drawing_format != "matplotlib-PNG":
                    warnings.warn("UtilityDistributionLogger does not support `plotly` format in this version. " +
                                  "Format for utility distribution is set as `matplotlib-PNG`", UserWarning)

                fig.savefig(os.path.join(directory, "utility_distribution.png"), dpi=PNG_DPI)

            plt.close(fig)

    @staticmethod
    def get_pareto_nash_kalai(domain_no: str) -> Tuple[np.ndarray, BidPoint, BidPoint]:
        preference_A, preference_B = domain_loader(domain_no)

        bid_space = BidSpace(preference_A, preference_B)

        pareto_points = bid_space.pareto

        pareto = []

        for pareto_point in pareto_points:
            pareto.append([pareto_point.utility_a, pareto_point.utility_b])

        return np.array(pareto), bid_space.nash_point, bid_space.kalai_point
