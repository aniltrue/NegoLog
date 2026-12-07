from typing import TYPE_CHECKING, List

from nenv.PairingScheme.AbstractPairingScheme import AbstractPairingScheme, NegotiationCombination

if TYPE_CHECKING:
    from nenv.utils.TournamentConfig import TournamentConfig


class OneVsAll(AbstractPairingScheme):
    """
        The target agent (i.e., the first agent in the configuration) negotiates with each other agent in each domain,
        for both sides (i.e., AgentA and AgentB). The other agents do not negotiate with each other. If
        *self_negotiation* is enabled, the target agent also negotiates with itself once. It is generally preferred for
        Reinforcement Learning or collecting data from the perspective of a single agent.
    """

    def generate(self, config: "TournamentConfig") -> List[NegotiationCombination]:
        combinations = []

        target_agent = config.agents[0]

        for domain in config.domains:
            for other_agent in config.agents:
                if other_agent is target_agent and not config.self_negotiation:
                    continue

                for repeat_suffix in self.repeat_suffixes(config):
                    combinations.append((target_agent, other_agent, domain, repeat_suffix))

                    if other_agent is not target_agent:  # Self-negotiation is added once
                        combinations.append((other_agent, target_agent, domain, repeat_suffix))

        return combinations
