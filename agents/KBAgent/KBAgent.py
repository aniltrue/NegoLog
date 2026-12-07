import json
import math
import os
from typing import Dict, List, Optional

import numpy as np

import nenv
from nenv import Action, Bid
from opponent_models import ClassicFrequencyOpponentModel
from nenv.utils import reservation_floor


class KBAgent(nenv.AbstractAgent):
    """
        **KBAgent by Yinon Oshrat, Raz Lin and Sarit Kraus (adapted to NegoLog)**:
            KBAgent uses past negotiation sessions of others as a knowledge base (KB) for general opponent modeling. It
            estimates the probability of each offer to be proposed by the opponent in each period via kernel density
            estimation (KDE), the probability of each offer to be accepted by the opponent, and the average utility of
            the opponent in the agreements. It proposes offers sorted by their QOValue with a concession rate reaching
            this average utility at 80% of the negotiation, and accepts an offer above a time-dependent threshold
            calculated via backward induction. [Oshrat2009]_ This is not the original agent; its KB and some details are
            adapted to NegoLog, as listed below.

        Adaptations to NegoLog:
            - **Knowledge base**: Instead of human negotiations, the KB is built from a NegoLog tournament (20 rounds,
              all Human domains) via ``build_kb.py``. The agents designed for long negotiations that rarely reach an
              agreement in 20 rounds (below 25%), ParsAgent and the agents used for evaluation are excluded.
            - **Domain independence**: The offers in the KB are represented by their rank (Eq. 2 of the paper) in the
              utility function of the negotiator of that role. If the domain of the agent is in the KB, the sessions of
              that domain where the opponent plays the other role are used; otherwise, all sessions are pooled.
            - **Opponent types**: There is no known set of opponent types in NegoLog. Thus, a single type is assumed,
              and the utility of the opponent is estimated by the classical frequency-based opponent model instead of
              the Bayesian type identification.
            - **Periods**: The negotiation is divided into 20 periods by the negotiation time as in the KB, since the
              number of rounds is not known by the agent. The agent proposes a single offer in each period.
            - **Status quo**: The reservation value is the status quo. There is no time cost, no opt-out and no partial
              agreement.
            - **KDE**: Gaussian kernel with Scott's bandwidth, which is not specified in the paper.
            - **Offer list**: Listing 1 of the paper is followed when it differs from the example in the paper. After
              the end of the offer list, the agent repeats its last offer.

        .. [Oshrat2009] Oshrat, Y., Lin, R., Kraus, S. (2009). Facing the Challenge of Human-Agent Negotiations via Effective General Opponent Modeling. In: Proceedings of the 8th International Conference on Autonomous Agents and Multiagent Systems (AAMAS 2009), pp. 377–384. <https://www.ifaamas.org/Proceedings/aamas09/pdf/01_Full%20Papers/05b_18_99_FP_0405.pdf>
    """

    NUMBER_OF_PERIODS: int = 20                 #: Number of periods, as in the KB
    CONCESSION_TIME: float = 0.8                #: Ratio of the periods to reach the expected utility of the opponent
    GRID_SIZE: int = 1001                       #: Number of the grid points to evaluate the KDE in the rank space

    opponent_model: ClassicFrequencyOpponentModel   #: Frequency-based opponent model to estimate the opponent utility
    density: np.ndarray                         #: KDE of the proposed offers of the opponent for each period on the grid
    acceptable_ranks: np.ndarray                #: Sorted ranks of the acceptable offers of the opponent
    acceptable_counts: np.ndarray               #: Cumulative counts of the acceptable offers below each rank
    expected_opp_avg: float                     #: Average rank of the opponent in the agreements (ExpectedOppAvg)
    utilities: np.ndarray                       #: Utility of each bid
    ranks: np.ndarray                           #: Rank of each bid (Eq. 2)
    offer_list: List[int]                       #: Indices of the bids in the offer list
    concession_rate: float                      #: Concession rate on the offer list
    thresholds: List[float]                     #: Acceptance threshold of each period
    period: int                                 #: Current period

    @property
    def name(self) -> str:
        return "KBAgent"

    def initiate(self, opponent_name: Optional[str]):
        with open(os.path.join(os.path.dirname(__file__), "kb.json"), "r") as f:
            kb: Dict[str, dict] = json.load(f)

        # The sessions of the same domain where the opponent plays the other role, otherwise all sessions
        folder, file_name = os.path.split(self.preference.profile_json_path)
        domain_name = os.path.basename(folder)[len("domain"):]
        key = f"{domain_name}/{'B' if file_name == 'profileA.json' else 'A'}"

        records = [kb[key]] if file_name in ("profileA.json", "profileB.json") and key in kb else list(kb.values())

        self.utilities = np.array([bid.utility for bid in self.preference.bids])
        self.ranks = self.rank(self.utilities)

        # KDE of the proposed offers for each period
        grid = np.linspace(0., 1., self.GRID_SIZE)

        self.density = np.zeros((self.NUMBER_OF_PERIODS, self.GRID_SIZE))

        for period in range(self.NUMBER_OF_PERIODS):
            ranks = np.concatenate([record["proposed"][period][0] for record in records])
            counts = np.concatenate([record["proposed"][period][1] for record in records])

            n = counts.sum()
            mean = np.sum(counts * ranks) / n
            std = math.sqrt(np.sum(counts * (ranks - mean) ** 2) / (n - 1))
            bandwidth = max(std * n ** (-1. / 5.), 1. / len(self.utilities))  # Scott's rule, at least the rank resolution

            self.density[period] = np.sum(counts * np.exp(-.5 * ((grid[:, None] - ranks) / bandwidth) ** 2), axis=1)

        # Acceptable offers
        ranks = np.concatenate([record["acceptable"][0] for record in records])
        counts = np.concatenate([record["acceptable"][1] for record in records])

        order = np.argsort(ranks)

        self.acceptable_ranks = ranks[order]
        self.acceptable_counts = np.concatenate([[0], np.cumsum(counts[order])])

        # ExpectedOppAvg
        ranks = np.concatenate([record["agreements"][0] for record in records])
        counts = np.concatenate([record["agreements"][1] for record in records])

        self.expected_opp_avg = np.sum(counts * ranks) / counts.sum()

        self.opponent_model = ClassicFrequencyOpponentModel(self.preference)
        self.period = -1

    def receive_offer(self, bid: Bid, t: float):
        self.opponent_model.update(bid, t)

    @reservation_floor
    def act(self, t: float) -> Action:
        period = min(int(t * self.NUMBER_OF_PERIODS), self.NUMBER_OF_PERIODS - 1)

        # The offer list and the thresholds are updated with the opponent model in each period
        if period != self.period:
            self.period = period
            self.update_strategy()

        if self.can_accept() and self.preference.get_utility(self.last_received_bids[-1]) >= self.thresholds[period]:
            return self.accept_action

        return nenv.Offer(self.preference.bids[self.offer_of(period)])

    def rank(self, utilities: np.ndarray) -> np.ndarray:
        """
            Eq. 2: The rank of an offer is its order (from 1 to ``|O|``) in ascending order of the utility divided by the
            number of offers. The offers with the same utility have the same rank.

            :param utilities: Utility of each bid
            :return: Rank of each bid
        """
        return np.searchsorted(np.sort(utilities), utilities + 1e-9, side="right") / len(utilities)

    def acceptance_probability(self, rank: float) -> float:
        """
            Q(o): The ratio of the acceptable offers with a lower rank for the opponent than the given offer.

            :param rank: Rank of the offer for the opponent
            :return: Acceptance probability
        """
        return self.acceptable_counts[np.searchsorted(self.acceptable_ranks, rank, side="left")] / self.acceptable_counts[-1]

    def offer_of(self, period: int) -> int:
        """
            The offer in the given period, based on the concession rate. After the end of the offer list, the last
            offer is repeated.

            :param period: Period
            :return: Index of the bid to offer
        """
        return self.offer_list[min(math.floor(period * self.concession_rate), len(self.offer_list) - 1)]

    def update_strategy(self):
        """
            Generate the offer list and the concession rate (Listing 1), then calculate the acceptance thresholds via
            backward induction (Eq. 4-7) with the estimated utility of the opponent.

            :return: Nothing
        """
        opp_utilities = np.array([self.opponent_model.preference.get_utility(bid) for bid in self.preference.bids])
        opp_ranks = self.rank(opp_utilities)

        # Eq. 1 and 3: QOValue with the Luce numbers
        lu_a = self.utilities / self.utilities.sum()
        lu_b = opp_utilities / opp_utilities.sum()

        qo_values = np.minimum(self.ranks * lu_a, (lu_a + lu_b) * opp_ranks)

        sorted_list = np.argsort(-qo_values, kind="stable")

        # Listing 1
        self.offer_list = [int(sorted_list[0])]
        max_util = opp_ranks[sorted_list[0]]
        concession_index = 0

        for i in sorted_list[1:]:
            if opp_ranks[i] > max_util and self.utilities[i] > self.preference.reservation_value:
                self.offer_list.append(int(i))
                max_util = opp_ranks[i]

                if concession_index == 0 and opp_ranks[i] > self.expected_opp_avg:
                    concession_index = len(self.offer_list) - 1

        self.concession_rate = concession_index / (self.CONCESSION_TIME * self.NUMBER_OF_PERIODS)

        # P(o, t): KDE on the ranks of the opponent, normalized over the bids
        grid = np.linspace(0., 1., self.GRID_SIZE)

        self.thresholds = [0.] * self.NUMBER_OF_PERIODS

        expected_utility = 0.

        for period in reversed(range(self.NUMBER_OF_PERIODS)):
            probabilities = np.interp(opp_ranks, grid, self.density[period])
            probabilities /= probabilities.sum()

            if period == self.NUMBER_OF_PERIODS - 1:  # Eq. 4-5: Accept any offer above the status quo
                threshold = self.preference.reservation_value
            else:  # Eq. 7
                offer = self.offer_of(period + 1)
                q = self.acceptance_probability(opp_ranks[offer])

                threshold = q * self.utilities[offer] + (1. - q) * expected_utility

            self.thresholds[period] = threshold

            # Eq. 5-6: The offers below the threshold are rejected, and their expected utility is the threshold
            expected_utility = np.sum(probabilities * np.maximum(self.utilities, threshold))
