"""
    Summarizes the tournament log of a result directory: per agent (both sides), and for a focus agent per opponent and
    per domain property (size / opposition / balance parsed from generated domain names). Run from the repository root.

    Examples:
        python .agents/skills/negolog-experiment/scripts/summarize.py results/tournament_example
        python .agents/skills/negolog-experiment/scripts/summarize.py results/my_agent --agent MyAgent
"""
import argparse
import glob
import os
import re
import sys

import pandas as pd

sys.path.insert(0, os.getcwd())

from nenv.utils import LogTable

FORMATS = {".csv": "CSV", ".parquet": "Parquet", ".xlsx": "Excel"}


def load(result_dir: str) -> pd.DataFrame:
    for path in glob.glob(os.path.join(result_dir, "results.*")):
        extension = os.path.splitext(path)[1]

        if extension in FORMATS:
            log_format = FORMATS[extension]

            if log_format == "CSV" and ";" in open(path, encoding="utf-8").readline():
                log_format = "CSV-Semicolon"

            return LogTable.load(path, log_format).to_data_frame("TournamentResults")

    raise SystemExit(f"No results file in {result_dir}")


def per_side(results: pd.DataFrame) -> pd.DataFrame:
    frames = []

    for side, other in [("A", "B"), ("B", "A")]:
        frame = pd.DataFrame({
            "Agent": results[f"Agent{side}"], "Opponent": results[f"Agent{other}"],
            "Domain": results["DomainName"].astype(str), "Utility": results[f"Agent{side}Utility"],
            "OpponentUtility": results[f"Agent{other}Utility"], "Agreement": results["Result"] == "Agreement",
            "Problem": results["Result"].isin(["Error", "TimedOut"]), "Round": results["Round"],
            "SocialWelfare": results["SocialWelfare"], "ProductScore": results["ProductScore"],
        })

        if "NashDistance" in results.columns:
            frame["NashDistance"] = results["NashDistance"]

        frames.append(frame)

    frame = pd.concat(frames, ignore_index=True)

    for name, pattern in [("Size", r"(?:^|_)(S|M|L|XL)_Opp"), ("Opposition", r"(Opp\w+?)_"), ("Balance", r"(Bal\w+?)(?:_|$)")]:
        frame[name] = frame["Domain"].str.extract(pattern)[0]

    return frame


def table(frame: pd.DataFrame, by: str) -> pd.DataFrame:
    columns = {"Sessions": ("Utility", "size"), "Utility": ("Utility", "mean"), "UtilityStd": ("Utility", "std"),
               "OppUtility": ("OpponentUtility", "mean"), "Agreement": ("Agreement", "mean"),
               "Problems": ("Problem", "sum"), "Rounds": ("Round", "mean"), "SocialWelfare": ("SocialWelfare", "mean")}

    if "NashDistance" in frame.columns:
        columns["NashDist"] = ("NashDistance", "mean")

    return frame.groupby(by).agg(**columns).round(3)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Summarize a NegoLog result directory.")
    parser.add_argument("result_dir")
    parser.add_argument("--agent", help="Focus agent name (as in the logs)")
    args = parser.parse_args()

    data = per_side(load(args.result_dir))

    print("=== Per agent (both sides)")
    print(table(data, "Agent").sort_values("Utility", ascending=False).to_string())

    if args.agent:
        focus = data[data["Agent"] == args.agent]

        if len(focus) == 0:
            raise SystemExit(f"No sessions of {args.agent}; names: {sorted(data['Agent'].unique())}")

        print(f"\n=== {args.agent} per opponent")
        print(table(focus, "Opponent").sort_values("Utility").to_string())

        for column in ["Size", "Opposition", "Balance"]:
            if focus[column].notna().any():
                print(f"\n=== {args.agent} per {column.lower()} (generated domains)")
                print(table(focus.dropna(subset=[column]), column).to_string())
