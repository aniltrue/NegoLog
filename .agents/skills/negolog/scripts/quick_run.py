"""
    Quick NegoLog run for development: runs a small tournament (or the given configuration) without opening the result
    folder, then prints a compact report (errors, time-outs, agreement rate and utilities per agent, and opponent model
    metrics when they are logged). Run it from the repository root.

    Examples:
        python .agents/skills/negolog/scripts/quick_run.py --agents my_agent.MyAgent BoulwareAgent HardHeaded
        python .agents/skills/negolog/scripts/quick_run.py --agents BoulwareAgent HardHeaded \
            --estimators my_model.MyModel ClassicFrequencyOpponentModel
        python .agents/skills/negolog/scripts/quick_run.py --config tournament_configurations/quickstart.yaml
"""
import argparse
import os
import sys
import warnings

sys.path.insert(0, os.getcwd())  # Components of the user are imported from the repository root

import nenv
import nenv.Tournament
from nenv.utils import LogTable
from nenv.utils.TournamentConfig import load_tournament_config

DEFAULT_DOMAINS = ["NoNoise_S_OppLow_BalZero_1", "NoNoise_S_OppMed_BalZero_1", "NoNoise_S_OppHigh_BalZero_1"]


def parse_args():
    parser = argparse.ArgumentParser(description="Quick NegoLog run with a compact report.")
    parser.add_argument("--config", help="Tournament configuration (YAML). The other arguments override it.")
    parser.add_argument("--agents", nargs="+", help="Agents (class names or import paths, e.g., my_agent.MyAgent)")
    parser.add_argument("--domains", nargs="+", help=f"Domains or namespaces (default: {DEFAULT_DOMAINS})")
    parser.add_argument("--estimators", nargs="+", help="Opponent models to evaluate")
    parser.add_argument("--loggers", nargs="+", help="Extra loggers (BidSpaceLogger is always added)")
    parser.add_argument("--deadline-round", type=int, help="Round deadline (default 100 without --config)")
    parser.add_argument("--deadline-time", type=float, help="Time deadline in seconds")
    parser.add_argument("--pairing", help="Pairing scheme, e.g., OneVsAll (the first agent vs. the others)")
    parser.add_argument("--repeat", type=int, help="Repetitions of each negotiation")
    parser.add_argument("--learning", action="store_true", help="Enable learning across sessions")
    parser.add_argument("--n-worker", type=int, help="Parallel worker processes (default 1; -1 all threads, -3 all but two, recommended)")
    parser.add_argument("--seed", type=int, help="Random seed (default 42 without --config)")
    parser.add_argument("--result-dir", help="Result directory (default results/quick_run)")

    return parser.parse_args()


def build_config(args):
    overrides = {}

    if args.agents:
        overrides["agents"] = args.agents
    if args.domains:
        overrides["domains"] = args.domains
    if args.estimators:
        overrides["estimators"] = args.estimators
    if args.deadline_round:
        overrides["deadline_round"] = args.deadline_round
    if args.deadline_time:
        overrides["deadline_time"] = args.deadline_time
    if args.pairing:
        overrides["pairing_scheme"] = args.pairing
    if args.repeat:
        overrides["repeat"] = args.repeat
    if args.learning:
        overrides["learning"] = True
    if args.n_worker:
        overrides["n_worker"] = args.n_worker
    if args.seed is not None:
        overrides["seed"] = args.seed
    if args.result_dir:
        overrides["result_dir"] = args.result_dir

    if args.config:
        config = load_tournament_config(args.config, overrides=overrides)
    else:
        if "agents" not in overrides:
            raise SystemExit("Give --agents or --config.")

        defaults = {"domains": DEFAULT_DOMAINS, "result_dir": "results/quick_run", "seed": 42}

        if "deadline_round" not in overrides and "deadline_time" not in overrides:
            defaults["deadline_round"] = 100

        defaults.update(overrides)
        config = load_tournament_config(defaults)

    # Always log the Nash/Kalai distances; add the estimator metrics when opponent models are given
    loggers = list(config.loggers) + [nenv.logger.BidSpaceLogger]

    if config.estimators:
        loggers.append(nenv.logger.EstimatorOnlyFinalMetricLogger)

    if args.loggers:
        loggers += args.loggers

    return load_tournament_config(config.model_dump(by_alias=True) | {"loggers": loggers, "clean_result_dir": True})


def report(config):
    results_path = os.path.join(config.result_dir, "results" + nenv.utils.log_extension(config.log_format))

    if not os.path.isfile(results_path):
        print("No results file:", results_path)
        return

    logs = LogTable.load(results_path, config.log_format)
    results = logs.to_data_frame("TournamentResults")

    print("\n=== Sessions:", len(results), "| result_dir:", config.result_dir)

    problems = results[results["Result"].isin(["Error", "TimedOut"])]

    if len(problems) > 0:
        print("\n!!! Errors / time-outs (see the console output above for the traceback):")
        print(problems[["AgentA", "AgentB", "DomainName", "Result", "Who", "Round"]].to_string(index=False))

    rows = []

    for side in ["A", "B"]:
        part = results[[f"Agent{side}", f"Agent{side}Utility", "Result", "Round", "SocialWelfare"]].copy()
        part.columns = ["Agent", "Utility", "Result", "Round", "SocialWelfare"]
        rows.append(part)

    import pandas as pd

    agents = pd.concat(rows)
    agents["Agreement"] = agents["Result"] == "Agreement"

    summary = agents.groupby("Agent").agg(Sessions=("Utility", "size"), Utility=("Utility", "mean"),
                                          AgreementRate=("Agreement", "mean"), Rounds=("Round", "mean"),
                                          SocialWelfare=("SocialWelfare", "mean"))

    print("\n=== Per agent (mean over its sessions, both sides)")
    print(summary.sort_values("Utility", ascending=False).round(3).to_string())

    if "NashDistance" in results.columns:
        print("\nMean Nash distance:", round(float(results["NashDistance"].mean()), 3))

    if config.estimators and len(logs.namespaces) > 1:  # Final opponent model metrics
        for name in logs.namespaces:
            if name == "TournamentResults":
                continue

            frame = logs.to_data_frame(name)
            columns = [c for c in frame.columns if any(k in c for k in ["RMSE", "Spearman", "Kendall", "Pearson"])]

            if columns:
                print(f"\n=== {name} (mean)")
                print(frame[columns].mean().round(3).to_string())


if __name__ == "__main__":
    warnings.simplefilter("ignore", category=DeprecationWarning)
    warnings.simplefilter("ignore", category=FutureWarning)

    arguments = parse_args()
    configuration = build_config(arguments)

    nenv.Tournament.open_folder = lambda path: None  # Do not open the result folder
    nenv.utils.set_drawing_format(configuration.drawing_format)

    nenv.Tournament(configuration).run()

    report(configuration)
