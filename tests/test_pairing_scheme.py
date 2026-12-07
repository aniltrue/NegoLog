"""Pairing schemes: the negotiations of a tournament generated from its configuration."""
import random
from collections import Counter

import pytest

from agents import BoulwareAgent, ConcederAgent, LinearAgent
from nenv import Tournament
from nenv.PairingScheme import AbstractPairingScheme, OneVsAll, RoundRobin
from nenv.utils.TournamentConfig import TournamentConfig, load_tournament_config


class TargetFirst(AbstractPairingScheme):
    """Custom pairing scheme loaded via its full path: only the first agent is AgentA."""

    def generate(self, config):
        return [(config.agents[0], agent, domain, suffix) for domain in config.domains for agent in config.agents[1:]
                for suffix in self.repeat_suffixes(config)]


def config(**overrides) -> TournamentConfig:
    """Construct a minimal configuration."""
    arguments = {"agents": [BoulwareAgent, ConcederAgent, LinearAgent],
                 "domains": ["NoNoise_S_OppMed_BalZero_2", "S_OppLow_BalZero_1"], "deadline_round": 1, **overrides}

    return TournamentConfig(**arguments)


def pairs(combinations) -> Counter:
    """Count the (AgentA, AgentB) pairs of the combinations."""
    return Counter((agent_a, agent_b) for agent_a, agent_b, *_ in combinations)


def test_default_pairing_scheme_is_round_robin():
    """Use RoundRobin when no pairing scheme is given."""
    assert config().pairing_scheme is RoundRobin


@pytest.mark.parametrize("path, expected", [("RoundRobin", RoundRobin), ("OneVsAll", OneVsAll),
                                            ("nenv.PairingScheme.OneVsAll", OneVsAll),
                                            (__name__ + ".TargetFirst", TargetFirst), (OneVsAll, OneVsAll)])
def test_pairing_scheme_is_loaded_from_class_name_full_path_or_class(path, expected):
    """Load the pairing scheme from its name in 'nenv.PairingScheme', its full path or the class itself."""
    assert config(pairing_scheme=path).pairing_scheme is expected


@pytest.mark.parametrize("path", [None, 1, ["RoundRobin"]])
def test_invalid_pairing_scheme_is_rejected(path):
    """Reject the values which are neither a class name nor a pairing scheme class."""
    with pytest.raises(ValueError):
        config(pairing_scheme=path)


@pytest.mark.parametrize("path", ["builtins.int", "agents.BoulwareAgent", BoulwareAgent])
def test_wrong_pairing_scheme_type_is_rejected(path):
    """Reject the classes which are not a subclass of AbstractPairingScheme."""
    with pytest.raises((TypeError, ValueError)):
        config(pairing_scheme=path)


@pytest.mark.parametrize("self_negotiation, expected", [(False, 6), (True, 9)])
def test_round_robin_pairs_each_agent_with_each_other_agent(self_negotiation, expected):
    """Each ordered pair negotiates once in each domain; the agents negotiate with themselves only if enabled."""
    combinations = RoundRobin()(config(self_negotiation=self_negotiation))

    assert pairs(combinations) == Counter({pair: 2 for pair in pairs(combinations)})
    assert len(pairs(combinations)) == expected
    assert all((agent, agent) in pairs(combinations) for agent in config().agents) == self_negotiation


@pytest.mark.parametrize("self_negotiation", [False, True])
def test_one_vs_all_pairs_only_the_first_agent_for_both_sides(self_negotiation):
    """The first agent negotiates with each other agent as AgentA and AgentB; others do not meet each other."""
    combinations = OneVsAll()(config(self_negotiation=self_negotiation))
    expected = {(BoulwareAgent, ConcederAgent), (ConcederAgent, BoulwareAgent),
                (BoulwareAgent, LinearAgent), (LinearAgent, BoulwareAgent)}

    if self_negotiation:  # Once, not for both sides
        expected.add((BoulwareAgent, BoulwareAgent))

    assert pairs(combinations) == Counter({pair: 2 for pair in expected})


@pytest.mark.parametrize("scheme", [RoundRobin, OneVsAll])
@pytest.mark.parametrize("self_negotiation", [False, True])
def test_combinations_are_unique_for_the_session_log_names(scheme, self_negotiation):
    """Each session has its own log file, so no combination is generated twice."""
    combinations = scheme()(config(self_negotiation=self_negotiation, repeat=3))

    assert len(combinations) == len(set(combinations))
    assert Counter(suffix for *_, suffix in combinations) == \
           {suffix: len(combinations) // 3 for suffix in ["", "_repeat2", "_repeat3"]}


@pytest.mark.parametrize("scheme", [RoundRobin, OneVsAll, TargetFirst])
def test_shuffle_changes_only_the_order(scheme):
    """Shuffle the generated combinations for each pairing scheme without changing them."""
    ordered = scheme()(config())
    random.seed(0)
    shuffled = scheme()(config(shuffle=True))

    assert shuffled != ordered and sorted(map(str, shuffled)) == sorted(map(str, ordered))


def test_name_is_the_class_name():
    """The default name of a pairing scheme is its class name."""
    assert RoundRobin().name == "RoundRobin" and TargetFirst().name == "TargetFirst"


def test_tournament_runs_the_negotiations_of_the_pairing_scheme(tmp_path):
    """The tournament generates and runs the negotiations via the configured pairing scheme."""
    configuration = load_tournament_config({"agents": ["BoulwareAgent", "ConcederAgent", "LinearAgent"],
                                            "domains": ["NoNoise_S_OppMed_BalZero_2"], "deadline_round": 1,
                                            "pairing_scheme": "OneVsAll", "result_dir": str(tmp_path / "results")})
    tournament = Tournament(configuration)

    assert tournament.generate_combinations() == OneVsAll()(configuration)

    tournament.run()

    assert len(list((tmp_path / "results" / "sessions").iterdir())) == 4
