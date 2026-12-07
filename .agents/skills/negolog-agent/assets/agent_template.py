from typing import List, Optional

import nenv
from nenv import Action, Bid
from opponent_models import ClassicFrequencyOpponentModel


class TemplateAgent(nenv.AbstractAgent):
    r"""
        **Template Agent**:
            A BOA template: a time-dependent (Boulware) target utility following a Bézier curve [Vahidov2017]_, the
            best bid for the opponent (estimated by a frequency model) among the bids around the target utility, and
            AC_Next with an end-game acceptance of the best received offer [BOAComponents]_ [Baarslag2014]_.

        **Target Utility Calculation** based on [Vahidov2017]_:

        .. math::
            {TU} = (1 - t)^2 P_0 + 2 (1 - t) t P_1 + t^2 P_2

        .. [BOAComponents] Tim Baarslag, Koen Hindriks, Mark Hendrikx, Alexander Dirkzwager, and Catholijn Jonker. 2014. Decoupling Negotiating Agents to Explore the Space of Negotiation Strategies. Springer Japan, Tokyo, 61–83. <https://doi.org/10.1007/978-4-431-54758-7_4>
        .. [Vahidov2017] Rustam M. Vahidov, Gregory E. Kersten, and Bo Yu. 2017. Human-Agent Negotiations: The Impact Agents’ Concession Schedule and Task Complexity on Agreements. In 50th Hawaii International Conference on System Sciences, HICSS 2017. ScholarSpace / AIS Electronic Library (AISeL), Hawaii, 1–9.
        .. [Baarslag2014] Tim Baarslag, Koen Hindriks, and Catholijn Jonker. 2014. Effective acceptance conditions in real-time automated negotiation. Decision Support Systems 60 (2014), 68–77.
    """
    p0: float = 1.0                 #: Initial target utility
    p1: float = 0.85                #: Concession control: > (p0 + p2) / 2 Boulware, < (p0 + p2) / 2 Conceder
    p2: float = 0.6                 #: Final target utility (raised to the reservation value if it is higher)
    window: float = 0.03            #: Utility window around the target for the opponent-aware bid selection
    end_game_time: float = 0.98     #: After this time, accept the offer if it is the best received so far

    opponent_model: ClassicFrequencyOpponentModel   #: Own opponent model of the strategy (not the configured estimators)

    @property
    def name(self) -> str:
        return "TemplateAgent"

    def initiate(self, opponent_name: Optional[str]):
        self.opponent_model = ClassicFrequencyOpponentModel(self.preference)

        # Never concede below the reservation value; keep the curve shape by rescaling p1
        if self.preference.reservation_value > self.p2:
            ratio = (self.p0 + self.p2) / 2.
            self.p2 = self.preference.reservation_value
            self.p1 = min(self.p0, (self.p0 + self.p2) / 2. / ratio * self.p1)

    def receive_offer(self, bid: Bid, t: float):
        self.opponent_model.update(bid, t)

    def target_utility(self, t: float) -> float:
        target = (1. - t) ** 2 * self.p0 + 2. * (1. - t) * t * self.p1 + t ** 2 * self.p2

        return max(target, self.preference.reservation_value)

    def select_bid(self, target_utility: float) -> Bid:
        # At the floor, offer the reservation bid itself (not another bid with the same utility)
        if self.preference.reservation_bid is not None and target_utility <= self.preference.reservation_value:
            return self.preference.reservation_bid

        candidates: List[Bid] = self.preference.get_bids_at_range(target_utility, target_utility + self.window)

        if len(candidates) == 0:
            return self.preference.get_bid_at(target_utility)

        # The best bid for the opponent among the bids that are almost equally good for us
        return max(candidates, key=lambda bid: self.opponent_model.preference.get_utility(bid))

    def act(self, t: float) -> Action:
        target_utility = self.target_utility(t)
        bid = self.select_bid(target_utility)

        # Final check: never offer a bid below the reservation value (the reservation bid instead)
        offer = self.make_offer(bid)
        bid = offer.bid

        if self.can_accept():  # Never accept before receiving an offer
            received = self.last_received_bids[-1]

            if received.utility >= bid.utility and received.utility >= self.preference.reservation_value:  # AC_Next
                return self.accept_action

            best_received = max(self.last_received_bids)

            if t >= self.end_game_time and received.utility >= best_received.utility \
                    and received.utility >= self.preference.reservation_value:  # End-game acceptance
                return self.accept_action

        return offer
