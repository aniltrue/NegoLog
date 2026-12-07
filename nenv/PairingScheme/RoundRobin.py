from typing import TYPE_CHECKING, List

from nenv.PairingScheme.AbstractPairingScheme import AbstractPairingScheme, NegotiationCombination

if TYPE_CHECKING:
    from nenv.utils.TournamentConfig import TournamentConfig


class RoundRobin(AbstractPairingScheme):
    """
        Each agent negotiates with each other agent in each domain, for both sides (i.e., AgentA and AgentB). If
        *self_negotiation* is enabled, each agent also negotiates with itself. It is the classical ANAC-style
        tournament, generally used for the main comparisons of the agents.
    """

    def generate(self, config: "TournamentConfig") -> List[NegotiationCombination]:
        combinations = []

        for domain in config.domains:
            for agent_class_1 in config.agents:
                for agent_class_2 in config.agents:
                    if not config.self_negotiation and agent_class_1 is agent_class_2:
                        continue

                    for repeat_suffix in self.repeat_suffixes(config):
                        combinations.append((agent_class_1, agent_class_2, domain, repeat_suffix))

        return combinations
