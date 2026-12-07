"""
    Compares the target agents of several OneVsAll result directories (ablation study, baseline / benchmark
    comparison): same opponents, domains, deadline, repeat and seed, only the target (first) agent differs.

    The test is the one of *nenv.logger.StatisticalTestLogger*: the instances (opponent, domain, side; repetitions
    averaged) are paired, the mean difference is tested via the crossed bootstrap over the opponents and the domains
    [Owen2007] and the comparisons of the reference are adjusted via Holm [Holm1979]. A Wilcoxon / paired t-test over
    the sessions would treat the sessions sharing an opponent or a domain as independent and over-report significance.
    Run from the repository root.

    Examples:
        python .agents/skills/negolog-experiment/scripts/compare.py results/abl_full results/abl_no_model results/abl_micro
        python .agents/skills/negolog-experiment/scripts/compare.py "results/abl_*" --reference FullAgent
"""
import argparse
import glob
import os
import sys

import pandas as pd

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from nenv.logger import StatisticalTestLogger  # noqa: E402
from summarize import load  # noqa: E402


class Logs:
    """Minimal stand-in for *LogTable* (only *to_data_frame* is used by *StatisticalTestLogger.get_instances*)."""

    def __init__(self, frame: pd.DataFrame):
        self.frame = frame

    def to_data_frame(self, _: str) -> pd.DataFrame:
        return self.frame


def target_of(results: pd.DataFrame, result_dir: str) -> str:
    agents = set(results["AgentA"]) | set(results["AgentB"])
    targets = [a for a in agents if ((results["AgentA"] == a) | (results["AgentB"] == a)).all()]

    if len(targets) != 1:
        raise SystemExit(f"{result_dir}: no single target agent (OneVsAll expected); candidates: {sorted(targets)}")

    return targets[0]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Compare the target agents of OneVsAll result directories.")
    parser.add_argument("result_dirs", nargs="+")
    parser.add_argument("--reference", help="Reference target agent name, chosen before seeing the results "
                                            "(default: the first directory's target)")
    parser.add_argument("--n-bootstrap", type=int, default=10000)
    args = parser.parse_args()

    dirs = [d for pattern in args.result_dirs for d in sorted(glob.glob(pattern)) or [pattern]]
    frames, targets = [], []

    for result_dir in dirs:
        results = load(result_dir)
        target = target_of(results, result_dir)
        targets.append(target)
        frames.append(results)

    if len(set(targets)) != len(targets):
        raise SystemExit(f"Each run needs a target agent with a unique name: {targets}")

    reference = args.reference or targets[0]

    if reference not in targets:
        raise SystemExit(f"Unknown reference {reference}; targets: {targets}")

    logger = StatisticalTestLogger(dirs[0])  # Only its test is used; nothing is written
    logger.n_bootstrap = args.n_bootstrap
    instances = logger.get_instances(Logs(pd.concat(frames, ignore_index=True)), targets)
    instances = instances.loc[instances.index.get_level_values("Agent").isin(targets)]

    # Common instances only (the same opponent, domain and side in every run)
    keys = [set(instances.loc[t].index) for t in targets]
    common = set.intersection(*keys)
    print(f"Targets: {targets}; reference: {reference}; common instances (opponent, domain, side): {len(common)}")

    if any(len(k) != len(common) for k in keys):
        print("Warning: the runs differ in opponents/domains; only the common instances are compared.")

    instances = instances.loc[[i for i in instances.index if i[1:] in common]]

    metrics = [m for m, _, _ in logger.metrics if m in instances.columns]
    print("\n=== Means over the common instances")
    print(instances.groupby(level="Agent")[metrics].mean().loc[targets].round(3).to_string())

    rows = []

    for target in targets:
        if target != reference:
            for row in logger.compare(instances, reference, target):
                rows.append({"Compared": target, **row})

    if rows:
        tests = pd.DataFrame(rows)
        tests["AdjustedPValue"] = tests.groupby("Metric")["PValue"].transform(logger.adjust)
        tests["Stars"] = tests["AdjustedPValue"].map(logger.stars)
        lower = {m for m, _, low in logger.metrics if low}
        tests["Direction"] = tests["Metric"].map(lambda m: "lower better" if m in lower else "higher better")
        print(f"\n=== {reference} - compared (crossed bootstrap over opponents and domains, Holm per metric)")
        print(tests[["Metric", "Compared", "Opponents", "Domains", "Instances", "MeanDifference", "StdError",
                     "AdjustedPValue", "Stars", "Direction"]].round(4).to_string(index=False))

    print("\n=== Utility per opponent")
    print(instances["Utility"].groupby(level=["Agent", "Opponent"]).mean().unstack(0)[targets].round(3).to_string())
