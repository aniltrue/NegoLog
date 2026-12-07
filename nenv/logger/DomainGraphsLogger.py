from nenv.logger.FinalGraphsLogger import FinalGraphsLogger, LogTable
from typing import List
import os


class DomainGraphsLogger(FinalGraphsLogger):
    """
        DomainGraphsLogger is a variant of FinalGraphsLogger, which draws the corresponding graphs domain by domain.
    """
    def on_tournament_end(self, tournament_logs: LogTable, agent_names: List[str], domain_names: List[str],
                          estimator_names: List[str]):

        if not os.path.exists(self.get_path("domains/")):
            os.makedirs(self.get_path("domains/"))

        tournament_results = tournament_logs.to_data_frame("TournamentResults")

        for domain_name in domain_names:
            domain_dir = self.get_path("domains/Domain%s/" % domain_name)

            if not os.path.exists(domain_dir):
                os.makedirs(domain_dir)

            domain_tournament_results = tournament_results.loc[
                tournament_results["DomainName"].astype(str) == str(domain_name)]

            self.draw_opponent_based(domain_tournament_results, agent_names, domain_dir)
