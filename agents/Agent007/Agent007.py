from typing import Dict, Optional

import numpy as np

import nenv
from nenv import Action, Bid
from nenv.utils import reservation_floor


class Agent007(nenv.AbstractAgent):
    """
        **Agent007 by Bar Ilan University**:
            Agent007 offers the best of 500 random bids until 70% of the time. Then, it composes its bid issue by issue:
            among the values which are above the average for both its own evaluation and the offer frequencies, it
            selects the best value for itself in an important issue (i.e., the issue weight is not below the average),
            and the most frequently offered value otherwise. It accepts any offer after 97% of the time, an offer above
            0.5 after 90% and an offer above 0.6 after 80% of the time. [Aydogan2023]_

        ANAC 2022 (ANL) social welfare runner-up.

        *Note*: Agent007 does not learn across sessions; it saves only a placeholder text in the competition. The offer
        frequencies include its own offers, as in the original (each offered bid is labeled as a positive example,
        including its own). In the original, the issue weights and the value evaluations are read in the order of the
        profile, while the frequencies are in the order of the domain; the same issue and value order is used here.

        .. [Aydogan2023] Aydoğan, R., Baarslag, T., Fujita, K., Hoos, H.H., Jonker, C.M., Mohammad, Y., Renting, B.M. (2023). The 13th International Automated Negotiating Agent Competition Challenges and Results. In: Recent Advances in Agent-Based Negotiation: Applications and Competition Challenges. IJCAI 2022. Studies in Computational Intelligence, vol 1092. Springer, Singapore. <https://doi.org/10.1007/978-981-99-0561-4_5>
    """

    NUMBER_OF_SAMPLES: int = 500                #: Number of random bids to select the bid to offer
    offered: Dict[nenv.Issue, Dict[str, int]]   #: Number of offers (both sides) for each value under each issue

    @property
    def name(self) -> str:
        return "Agent007"

    def initiate(self, opponent_name: Optional[str]):
        self.offered = {issue: {value: 0 for value in issue.values} for issue in self.preference.issues}

    def count(self, bid: Bid):
        """
            Count the values of an offered bid.

            :param bid: Offered bid
            :return: Nothing
        """
        for issue, value in bid:
            self.offered[issue][value] += 1

    def receive_offer(self, bid: Bid, t: float):
        self.count(bid)

    @reservation_floor
    def act(self, t: float) -> Action:
        if self.should_accept(t):
            return self.accept_action

        bid = self.get_bid() if t > 0.7 else self.find_next_bid()

        self.count(bid)

        return nenv.Offer(bid)

    def should_accept(self, t: float) -> bool:
        """
            Accept any offer at the end, or a good enough offer near the end.

            :param t: Current negotiation time
            :return: Whether the last received offer is accepted
        """
        if not self.can_accept():
            return False

        utility = self.last_received_bids[-1].utility

        return t > 0.97 or (t > 0.9 and utility > 0.5) or (t > 0.8 and utility > 0.6)

    def find_next_bid(self) -> Bid:
        """
            Select the best of the random bids (the last one among the ties).

            :return: Selected bid
        """
        best_bid, best_utility = None, 0.

        for _ in range(self.NUMBER_OF_SAMPLES):
            bid = self.preference.bids[np.random.randint(len(self.preference.bids))]

            if bid.utility >= best_utility:
                best_bid, best_utility = bid, bid.utility

        return best_bid

    def get_bid(self) -> Bid:
        """
            Compose a bid issue by issue from the own evaluations and the offer frequencies, both relative to their
            averages.

            :return: Composed bid
        """
        issues = self.preference.issues
        average_weight = sum(self.preference.issue_weights[issue] for issue in issues) / len(issues)
        content = {}

        for issue in issues:
            weight = self.preference.issue_weights[issue] / average_weight

            offered = np.array([self.offered[issue][value] for value in issue.values], dtype=float)
            values = np.array([self.preference.value_weights[issue][value] for value in issue.values], dtype=float)

            offered = offered / offered.mean()
            values = values / values.mean()

            candidates = [i for i in range(len(issue.values)) if offered[i] >= 1 and values[i] >= 1]

            if len(candidates) == 0:
                value_id = np.argmax(values) if weight >= 1 else np.argmax(offered)  # Best for me or the opponent
            elif len(candidates) == 1:
                value_id = candidates[0]  # Best for both
            else:
                scores = values[candidates] if weight >= 1 else offered[candidates]
                value_id = candidates[int(np.argmax(scores))]

            content[issue] = issue.values[int(value_id)]

        return Bid(content, self.preference.get_utility(Bid(content)))
