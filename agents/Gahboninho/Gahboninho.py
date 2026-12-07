from typing import Optional

import nenv
from nenv import Action, Bid
from opponent_models import GahboninhoOpponentModel
from agents.Gahboninho.IssueManager import IssueManager
from nenv.utils import reservation_floor


class Gahboninho(nenv.AbstractAgent):
    """
        **Gahboninho by Mai Ben Adar, Nadav Sofy and Avshalom Elimelech**:
            Gahboninho tries to tackle strong opposition by putting pressure on the opponent. In the first rounds, it
            offers bids above 0.925 utility. Then, its target utility depends on the estimated *noise* of the opponent,
            i.e., how much the opponent changes its offers in response to our offers: the more the opponent concedes, the
            more stubborn Gahboninho is. Its concession increases in the last phases of the negotiation, and it offers the
            best received bid in the very last rounds. Near the deadline, the bids are filtered by the estimated opponent
            utility via its opponent model. [BenAdar2013]_

        ANAC 2011 runner-up.

        *Note*: In the original, the bids are generated within 5% of the session time. In NegoLog, the agent cannot
        observe the time passing within a call; therefore, all relevant bids are generated.

        .. [BenAdar2013] Ben Adar, M., Sofy, N., Elimelech, A. (2013). Gahboninho: Strategy for Balancing Pressure and Compromise in Automated Negotiation. In: Ito, T., Zhang, M., Robu, V., Matsuo, T. (eds) Complex Automated Negotiations: Theories, Models, and Software Competitions. Studies in Computational Intelligence, vol 435. Springer, Berlin, Heidelberg. <https://doi.org/10.1007/978-3-642-30737-9_13>
    """

    WereBidsFiltered: bool                      #: Whether the bids are filtered by the opponent model
    opponent_model: GahboninhoOpponentModel     #: Opponent model of Gahboninho
    IM: IssueManager                            #: Bidding and acceptance thresholds
    previousBid: Optional[Bid]                  #: The previous received bid
    OpponentBid: Optional[Bid]                  #: The last received bid
    RoundCount: int                             #: Number of the rounds
    FirstActions: int                           #: Remaining number of the first actions
    TotalFirstActions: int = 40                 #: Number of the first actions

    @property
    def name(self) -> str:
        return "Gahboninho"

    def initiate(self, opponent_name: Optional[str]):
        self.WereBidsFiltered = False
        self.previousBid = None
        self.OpponentBid = None
        self.RoundCount = 0
        self.FirstActions = self.TotalFirstActions

        self.opponent_model = GahboninhoOpponentModel(self.preference)
        self.IM = IssueManager(self.preference, self.opponent_model)

    def receive_offer(self, bid: Bid, t: float):
        self.previousBid = self.OpponentBid
        self.OpponentBid = bid

        if self.previousBid is not None:
            self.IM.ProcessOpponentBid(bid)
            self.opponent_model.update(bid, t)
        else:
            self.IM.learnBids(bid)

    @reservation_floor
    def act(self, t: float) -> Action:
        # Accept a very good offer in the first actions
        if self.can_accept() and self.FirstActions > 0 and self.OpponentBid is not None and \
                self.preference.get_utility(self.OpponentBid) > 0.95:
            return self.accept_action

        minimumUtility = self.IM.GetMinimumUtilityToAccept(t)

        if self.can_accept() and self.OpponentBid is not None and self.preference.get_utility(self.OpponentBid) >= minimumUtility:
            return self.accept_action

        self.RoundCount += 1

        # Filter the bids by the opponent model near the deadline
        if not self.WereBidsFiltered and (t > 0.9 or t + 3 * self.IM.BidsCreationTime > 1):
            self.WereBidsFiltered = True

            desiredResultEntries = int(self.RoundCount * (1 - t))

            if len(self.IM.Bids) > 200:
                self.IM.FilterBids(desiredResultEntries, t)

        # Offer the best bid until the opponent makes two offers
        if self.previousBid is None:
            self.IM.AddMyBidToStatistics(self.IM.maxBid)

            return nenv.Offer(self.IM.maxBid)

        if self.FirstActions >= 0 and t < 0.15:
            # The first actions are above 0.925
            myBid = self.IM.GenerateBidWithAtleastUtilityOf(0.925 + (1. - 0.925) / self.TotalFirstActions *
                                                            self.FirstActions)

            self.FirstActions -= 1
        else:
            myBid = self.IM.GenerateBidWithAtleastUtilityOf(self.IM.GetNextRecommendedOfferUtility(t))

            if self.IM.InFrenzy:
                myBid = self.IM.BestEverOpponentBid

        self.IM.AddMyBidToStatistics(myBid)

        return nenv.Offer(myBid)
