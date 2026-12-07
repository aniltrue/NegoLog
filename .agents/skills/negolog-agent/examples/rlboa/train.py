"""
    Iterative training loop: collect experiences (exploration) -> fit the Q-table (ExperienceLogger) -> evaluate
    (greedy policy, separate domains). Run from the repository root:

        python .agents/skills/negolog-agent/examples/rlboa/train.py --iterations 5 --run-dir results/rlboa_demo

    Both training and evaluation runs use the **OneVsAll** pairing: the learner (first agent) negotiates with every
    opponent on both sides (AgentA and AgentB), and the opponents do not negotiate with each other. RoundRobin would
    spend most of the time on opponent-vs-opponent sessions, which give no experience and do not measure the learner.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # q_agent, experience_logger
sys.path.insert(0, os.getcwd())

import nenv
import nenv.Tournament
from nenv.utils import LogTable
from nenv.utils.TournamentConfig import load_tournament_config

from experience_logger import ExperienceLogger
from q_agent import QLearningAgent

OPPONENTS = ["BoulwareAgent", "ConcederAgent", "LinearAgent", "HardHeaded", "MICROAgent", "NiceTitForTat"]
TRAIN_DOMAINS = ["NoNoise_S_OppLow_BalZero_1", "NoNoise_S_OppMed_BalZero_1", "NoNoise_S_OppHigh_BalZero_1"]
TEST_DOMAINS = ["NoNoise_S_OppLow_BalZero_2", "NoNoise_S_OppMed_BalZero_2", "NoNoise_S_OppHigh_BalZero_2"]


def run(domains, result_dir: str, epsilon: float, seed: int, repeat: int = 1) -> float:
    os.environ["NEGOLOG_Q_EPSILON"] = str(epsilon)  # Environment variables also reach the worker processes

    config = load_tournament_config({
        "agents": [QLearningAgent] + OPPONENTS,
        "domains": domains,
        "deadline_round": 50,
        "pairing_scheme": "OneVsAll",       # Required: only the learner negotiates, on both sides
        "repeat": repeat,
        "loggers": [ExperienceLogger] if epsilon > 0 else [],   # Fit only on the training runs
        "result_dir": result_dir,
        "seed": seed,
    })

    nenv.Tournament(config).run()

    results = LogTable.load(os.path.join(result_dir, "results.csv"), "CSV").to_data_frame("TournamentResults")
    utilities = [row["AgentAUtility"] if row["AgentA"] == "QLearningAgent" else row["AgentBUtility"]
                 for row in results.to_dict("records")]

    return sum(utilities) / len(utilities)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--iterations", type=int, default=5)
    parser.add_argument("--epsilon", type=float, default=0.2)
    parser.add_argument("--run-dir", default="results/rlboa_demo")
    args = parser.parse_args()

    os.environ["NEGOLOG_Q_TABLE"] = os.path.join(args.run_dir, "q_table.json")

    if os.path.isfile(os.environ["NEGOLOG_Q_TABLE"]):
        os.remove(os.environ["NEGOLOG_Q_TABLE"])  # Start from scratch

    nenv.Tournament.open_folder = lambda path: None
    nenv.utils.set_drawing_format("matplotlib-PNG")

    history = [("untrained", run(TEST_DOMAINS, os.path.join(args.run_dir, "eval_0"), 0., seed=0))]

    for iteration in range(1, args.iterations + 1):
        run(TRAIN_DOMAINS, os.path.join(args.run_dir, f"train_{iteration}"), args.epsilon, seed=iteration, repeat=2)
        history.append((f"iteration {iteration}",
                        run(TEST_DOMAINS, os.path.join(args.run_dir, f"eval_{iteration}"), 0., seed=0)))

    print("\nMean test utility of QLearningAgent:")

    for label, utility in history:
        print(f"  {label:>12}: {utility:.3f}")
