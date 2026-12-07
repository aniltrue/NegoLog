"""
    This script builds the knowledge base (KB) of KBAgent from the session logs of a tournament. For each domain and
    role (i.e., profile), it extracts the proposed offers in each period, the acceptable offers (i.e., proposed or
    accepted) and the agreements. Each offer is represented by its rank (Eq. 2 of KBAgent paper) in the utility
    function of the negotiator of that role, so that the KB can also be used in other domains.

    Example:
        python -m agents.KBAgent.build_kb results/kb_human --exclude ParsAgent HardHeaded
"""

import argparse
import json
import os
from collections import Counter
from typing import Dict, List

import numpy as np
import pandas as pd

from nenv.Preference import domain_loader

NUMBER_OF_PERIODS = 20  # Number of periods in KB (i.e., deadline round of the tournament)


def to_samples(counter: Counter) -> List[list]:
    """
        Convert the counter of the ranks into the sorted unique ranks and their counts.

        :param counter: Counter of the ranks
        :return: [ranks, counts]
    """
    ranks = sorted(counter.keys())

    return [ranks, [counter[rank] for rank in ranks]]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build the knowledge base of KBAgent from a tournament.")
    parser.add_argument("result_dir", help="Result directory of the tournament.")
    parser.add_argument("--exclude", nargs="*", default=[], help="Names of the agents excluded from the KB.")
    parser.add_argument("--output", default=os.path.join(os.path.dirname(__file__), "kb.json"),
                        help="Path of the KB file.")

    arguments = parser.parse_args()

    results = pd.read_csv(os.path.join(arguments.result_dir, "results.csv"), header=1)
    results = results[~results.AgentA.isin(arguments.exclude) & ~results.AgentB.isin(arguments.exclude)]

    kb: Dict[str, dict] = {}
    sorted_utilities: Dict[str, np.ndarray] = {}

    for domain_name in results.DomainName.unique():
        preferences = domain_loader(domain_name)

        for role, preference in zip(["A", "B"], preferences):
            key = f"{domain_name}/{role}"

            sorted_utilities[key] = np.sort([bid.utility for bid in preference.bids])

            kb[key] = {"proposed": [Counter() for _ in range(NUMBER_OF_PERIODS)],
                       "acceptable": Counter(),
                       "agreements": Counter()}

    for session in results.itertuples():
        path = os.path.join(arguments.result_dir, "sessions", f"{session.AgentA}_{session.AgentB}_Domain{session.DomainName}.csv")

        if not os.path.exists(path):  # Sessions failed before the first offer
            continue

        log = pd.read_csv(path, header=1, usecols=["Round", "Who", "Action", "AgentAUtility", "AgentBUtility"])

        for row in log.itertuples():
            key = f"{session.DomainName}/{row.Who}"
            utility = row.AgentAUtility if row.Who == "A" else row.AgentBUtility

            # Eq. 2: order / |O|, the ties have the same rank
            rank = round(np.searchsorted(sorted_utilities[key], utility + 1e-9, side="right") / len(sorted_utilities[key]), 6)

            kb[key]["acceptable"][rank] += 1

            if row.Action == "Offer":
                kb[key]["proposed"][min(row.Round, NUMBER_OF_PERIODS - 1)][rank] += 1
                continue

            # Agreement: the ranks for both sides
            kb[key]["agreements"][rank] += 1

            other = f"{session.DomainName}/{'B' if row.Who == 'A' else 'A'}"
            other_utility = row.AgentBUtility if row.Who == "A" else row.AgentAUtility
            other_rank = round(np.searchsorted(sorted_utilities[other], other_utility + 1e-9, side="right") / len(sorted_utilities[other]), 6)

            kb[other]["agreements"][other_rank] += 1

    output = {key: {"proposed": [to_samples(counter) for counter in data["proposed"]],
                    "acceptable": to_samples(data["acceptable"]),
                    "agreements": to_samples(data["agreements"])} for key, data in kb.items()}

    with open(arguments.output, "w") as f:
        json.dump(output, f)

    print(f"KB is saved into {arguments.output} ({len(output)} domain-role pairs).")
