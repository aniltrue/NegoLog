import random
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, List, Tuple

from nenv.Agent import AgentClass

if TYPE_CHECKING:  # TournamentConfig loads the pairing schemes
    from nenv.utils.TournamentConfig import TournamentConfig

NegotiationCombination = Tuple[AgentClass, AgentClass, str, str]
"""
    Negotiation combination: (AgentA class, AgentB class, domain name, repeat suffix)
"""


class AbstractPairingScheme(ABC):
    """
        Pairing scheme determines which agents negotiate with each other in which domains during a tournament. Each
        pairing scheme should be a subclass of *AbstractPairingScheme*. The sessions are shuffled after the generation
        if *shuffle* is enabled in the tournament configuration.

        Note that each combination must be unique, since its session log file name is generated from the agent names,
        domain name and repeat suffix.

        **Methods**:
            To extend *AbstractPairingScheme* class, following method must be implemented
                - **generate**: This method generates the negotiation combinations from the tournament configuration.
    """

    def __call__(self, config: "TournamentConfig") -> List[NegotiationCombination]:
        """
            This method generates the negotiation combinations and shuffles them if *shuffle* is enabled.

            :param config: Tournament configuration
            :return: List of (AgentA class, AgentB class, domain name, repeat suffix)
        """
        combinations = self.generate(config)

        if config.shuffle:
            random.shuffle(combinations)

        return combinations

    @abstractmethod
    def generate(self, config: "TournamentConfig") -> List[NegotiationCombination]:
        """
            This method generates the negotiation combinations. Each combination also includes the suffix of the
            session log file name to separate the repetitions (e.g., *_repeat2*). See *repeat_suffixes* method.

            :param config: Tournament configuration
            :return: List of (AgentA class, AgentB class, domain name, repeat suffix)
        """
        pass

    @property
    def name(self) -> str:
        """
            Name of the pairing scheme. *Default: Class name*

            :return: Name of the pairing scheme
        """
        return self.__class__.__name__

    @staticmethod
    def repeat_suffixes(config: "TournamentConfig") -> List[str]:
        """
            This method provides the suffixes of the session log file names for the repetitions.

            :param config: Tournament configuration
            :return: List of suffixes (e.g., ["", "_repeat2", "_repeat3"])
        """
        return ["" if i == 0 else "_repeat%d" % (i + 1) for i in range(config.repeat)]
