import bisect
import itertools
import math
import random
from typing import Dict, List, Optional

import nenv
from nenv import Bid, Issue
from opponent_models import GahboninhoOpponentModel


class IssueManager:
    """
        The bidding and acceptance thresholds of Gahboninho. It estimates the *noise* (i.e., how much the opponent
        changes its offers depending on our offers) to decide how much pressure to put on the opponent.

        NegoLog has no discount factor; therefore, the discount factor is 1 in the original equations.
    """

    preference: nenv.Preference                                 #: My preferences
    opponent_model: GahboninhoOpponentModel                     #: Opponent model of Gahboninho
    Noise: float                                                #: Estimated noise of the opponent
    FirstOfferGiven: bool                                       #: Whether the first offer is given
    Bids: Dict[float, Bid]                                      #: The bids to offer by their (unique) utilities
    BidUtilities: List[float]                                   #: Sorted keys of *Bids*
    relevantValuesPerIssue: Dict[Issue, List[str]]              #: The values at least as good as the first offer
    maxBid: Bid                                                 #: The bid with the maximum utility
    InFrenzy: bool                                              #: Whether the agent offers the best received bid
    BidsCreationTime: float = 0.                                #: The bids are generated without a time limit
    EffectiveDomainBids: float                                  #: Number of the relevant bids
    UtilityCollisionsLeft: int                                  #: Number of the remaining utility collisions
    CompromosingFactor: float                                   #: Ratio of the target utility to accept
    TimeDiffStart: float                                        #: Start time of the panic phase
    TimeDiffEnd: float                                          #: Last time of the panic phase
    RoundCountBeforePanic: float                                #: Number of the rounds in the panic phase
    PrevRecommendation: float                                   #: Previous target utility
    MaximalUtilityDecreaseRate: float                           #: Maximum decrease of the target utility in a round
    IncomingValueAppeareances: Dict[Issue, Dict[str, int]]      #: Value counts of the opponent's last 20 offers
    OutgoingValueAppeareances: Dict[Issue, Dict[str, int]]      #: Value counts of my offers
    CountdownToStatisticsRefreshing: int                        #: Remaining offers to refresh the noise
    PreviousAverageDistance: float                              #: Previous distance between the value statistics
    PreviousCountdownOpponentBestBidUtil: float                 #: Best received utility at the previous refresh
    BestEverOpponentBidUtil: float                              #: Best received utility
    WorstOpponentBidEvaluatedOpponentUtil: float                #: Lowest estimated opponent utility of the offers
    PrevWorstOpponentBidEvaluatedOpponentUtil: float            #: Lowest estimated opponent utility at the refresh
    PrevRoundWorstOpponentBidEvaluatedOpponentUtil: float       #: Estimated opponent utility in the last 20 offers
    BestEverOpponentBid: Optional[Bid]                          #: Best received bid
    OutgoingBidsCount: int                                      #: Number of my offers
    NoiseDecreaseRate: float                                    #: Change of the noise
    CountdownLength: int = 20                                   #: Number of the offers to refresh the noise
    random200: random.Random                                    #: Random object to order the relevant values
    random400: random.Random                                    #: Random object to resolve the utility collisions

    def __init__(self, preference: nenv.Preference, opponent_model: GahboninhoOpponentModel):
        """
            Constructor

            :param preference: My preferences
            :param opponent_model: Opponent model of Gahboninho
        """
        self.preference = preference
        self.opponent_model = opponent_model

        self.Noise = 0.4
        self.FirstOfferGiven = False
        self.Bids = {}
        self.BidUtilities = []
        self.relevantValuesPerIssue = {}
        self.maxBid = preference.bids[0]
        self.InFrenzy = False
        self.EffectiveDomainBids = 1.
        self.UtilityCollisionsLeft = 200000
        self.CompromosingFactor = 0.95
        self.TimeDiffStart = -1.
        self.TimeDiffEnd = -1.
        self.RoundCountBeforePanic = 1.
        self.PrevRecommendation = 1.
        self.MaximalUtilityDecreaseRate = 0.0009
        self.IncomingValueAppeareances = {issue: {} for issue in preference.issues}
        self.OutgoingValueAppeareances = {issue: {} for issue in preference.issues}
        self.CountdownToStatisticsRefreshing = self.CountdownLength
        self.PreviousAverageDistance = 0.2
        self.PreviousCountdownOpponentBestBidUtil = 1.
        self.BestEverOpponentBidUtil = 0.
        self.WorstOpponentBidEvaluatedOpponentUtil = 1.
        self.PrevWorstOpponentBidEvaluatedOpponentUtil = 1.
        self.PrevRoundWorstOpponentBidEvaluatedOpponentUtil = 1.
        self.BestEverOpponentBid = None
        self.OutgoingBidsCount = 0
        self.NoiseDecreaseRate = 0.01

        # NOTE: Own Random object as in the original implementation. It is seeded by the global random module, which
        # the tournament seeds for each session; thus, the sessions of this agent are reproducible.
        self.random200 = random.Random(random.getrandbits(64))
        self.random400 = random.Random(random.getrandbits(64))

    def EvaluateOpponentUtility(self, bid: Bid) -> float:
        """
            The estimated opponent utility. It is 0 before the opponent model is updated as in the original.

            :param bid: Target bid
            :return: Estimated opponent utility
        """
        if len(self.opponent_model.opponent_bids) == 0:
            return 0.

        return self.opponent_model.preference.get_utility(bid)

    def addBid(self, utility: float, bid: Bid):
        """
            Add the bid with its utility as the key.

            :param utility: The key of the bid
            :param bid: The bid
            :return: Nothing
        """
        if utility not in self.Bids:
            bisect.insort(self.BidUtilities, utility)

        self.Bids[utility] = bid

    def learnBids(self, bid: Bid):
        """
            Generate the bids whose values are at least as good as the values of the first received bid.

            :param bid: The first received bid
            :return: Nothing
        """
        # The values of each issue which are at least as good as the value in the first received bid
        for issue in self.preference.issues:
            minimum_evaluation = self.preference.value_weights[issue][bid[issue]]
            count = 0

            for value in issue.values:
                if self.preference.value_weights[issue][value] >= minimum_evaluation:
                    values = self.relevantValuesPerIssue.setdefault(issue, [])
                    values.insert(self.random200.randrange(len(values)) if len(values) > 0 else 0, value)
                    count += 1

            self.EffectiveDomainBids *= count

        # All combinations of the relevant values (the bids with the same utility get slightly lower utilities)
        issues = list(self.relevantValuesPerIssue.keys())

        for values in itertools.product(*[self.relevantValuesPerIssue[issue] for issue in issues]):
            new_bid = Bid({issue: value for issue, value in zip(issues, values)})
            new_bid.utility = self.preference.get_utility(new_bid)

            utility = new_bid.utility

            while self.UtilityCollisionsLeft > 0 and utility in self.Bids:
                self.UtilityCollisionsLeft -= 1

                # Java: 0.002 / (nextInt() % 9999999), where the remainder can be negative or zero (Infinity)
                remainder = math.fmod(self.random400.randint(-2 ** 31, 2 ** 31 - 1), 9999999)
                utility -= 0.002 / remainder if remainder != 0 else math.inf

            self.addBid(utility, new_bid)

        self.NoiseDecreaseRate = max(0.003, min(0.015, 0.01 * self.EffectiveDomainBids / 400.))

    def GetNextRecommendedOfferUtility(self, t: float) -> float:
        """
            The target utility to offer. The target depends on the noise and the best received utility, and it is
            lowered in the phases of the negotiation. Near the deadline, the agent panics; in the very last rounds, it
            offers the best received bid (frenzy).

            :param t: Current negotiation time
            :return: Target utility
        """
        if not self.FirstOfferGiven:
            self.FirstOfferGiven = True

            return 1.

        Min = 1.
        Max = Min * (1 + 6 * self.Noise)

        if t < 0.85:
            Min *= max(self.BestEverOpponentBidUtil, 0.9125)
        elif t <= 0.92:
            self.CompromosingFactor = 0.94
            Min *= max(self.BestEverOpponentBidUtil, 0.84)
            Max /= Min
        elif t <= 0.94:
            self.CompromosingFactor = 0.93
            Min *= max(self.BestEverOpponentBidUtil, 0.775)
            Max /= Min
        elif t <= 0.985 * Min and (self.BestEverOpponentBidUtil <= 0.25 or
                                   t <= 1 - 3 * (self.TimeDiffEnd - self.TimeDiffStart) / self.RoundCountBeforePanic):
            self.CompromosingFactor = 0.91
            self.MaximalUtilityDecreaseRate = 0.001
            Min *= max(self.BestEverOpponentBidUtil, 0.7)
            Max /= Min
            self.TimeDiffStart = self.TimeDiffEnd = t
        elif t <= 0.9996 and (self.BestEverOpponentBidUtil <= 0.25 or
                              t <= 1 - 3 * (self.TimeDiffEnd - self.TimeDiffStart) / self.RoundCountBeforePanic):
            # Panic phase
            self.TimeDiffEnd = t
            self.RoundCountBeforePanic += 1
            self.MaximalUtilityDecreaseRate = 0.001 + 0.01 * (t - 0.985) / 0.015

            if self.BestEverOpponentBidUtil < 0.375:
                Min *= 0.4375
                self.CompromosingFactor = 0.8
            else:
                Min *= self.BestEverOpponentBidUtil
                self.CompromosingFactor = 0.95

            Max /= Min
        else:
            # Frenzy phase
            self.CompromosingFactor = 0.92

            if self.BestEverOpponentBidUtil < 0.25:
                Min = 0.25
                Max = 1.
            else:
                Min = Max = self.BestEverOpponentBidUtil
                self.InFrenzy = True

            self.MaximalUtilityDecreaseRate = 1.

        Max = max(Max, Min)

        NextOfferUtility = min(1., Max - (Max - Min) * t)

        # Limit the change of the target utility
        if NextOfferUtility + self.MaximalUtilityDecreaseRate < self.PrevRecommendation:
            NextOfferUtility = self.PrevRecommendation - self.MaximalUtilityDecreaseRate
        elif NextOfferUtility - 0.005 > self.PrevRecommendation:
            NextOfferUtility = self.PrevRecommendation + 0.005

        self.PrevRecommendation = NextOfferUtility

        return NextOfferUtility

    def GetMinimumUtilityToAccept(self, t: float) -> float:
        """
            The minimum utility to accept: the compromising factor multiplied by the target utility.

            :param t: Current negotiation time
            :return: Minimum utility to accept
        """
        compromisingFactor = self.CompromosingFactor

        return compromisingFactor * self.GetNextRecommendedOfferUtility(t)

    def AddMyBidToStatistics(self, bid: Bid):
        """
            Count the values of my offer.

            :param bid: My offer
            :return: Nothing
        """
        self.OutgoingBidsCount += 1

        for issue in self.preference.issues:
            self.OutgoingValueAppeareances[issue][bid[issue]] = self.OutgoingValueAppeareances[issue].get(bid[issue], 0) + 1

    def ProcessOpponentBid(self, bid: Bid):
        """
            Collect the statistics of the opponent's offers. After every 20 offers, the noise is updated: the noise
            increases if the opponent's offers become more similar to our offers, or the opponent does not concede.

            :param bid: Received bid
            :return: Nothing
        """
        if self.CountdownToStatisticsRefreshing > 0:
            utility = self.preference.get_utility(bid)

            if utility > self.BestEverOpponentBidUtil:
                self.BestEverOpponentBidUtil = utility
                self.BestEverOpponentBid = bid
                self.addBid(self.BestEverOpponentBidUtil, self.BestEverOpponentBid)

            opponentUtility = self.EvaluateOpponentUtility(bid)

            if self.PrevRoundWorstOpponentBidEvaluatedOpponentUtil < opponentUtility:
                self.PrevRoundWorstOpponentBidEvaluatedOpponentUtil = opponentUtility

            if self.WorstOpponentBidEvaluatedOpponentUtil > opponentUtility:
                self.WorstOpponentBidEvaluatedOpponentUtil = opponentUtility

            self.CountdownToStatisticsRefreshing -= 1

            for issue in self.preference.issues:
                self.IncomingValueAppeareances[issue][bid[issue]] = self.IncomingValueAppeareances[issue].get(bid[issue], 0) + 1

            return

        # Similarity between the value statistics of our offers and the opponent's last offers
        averageDistance = 0.

        for issue in self.preference.issues:
            for value, count in self.OutgoingValueAppeareances[issue].items():
                if value in self.IncomingValueAppeareances[issue]:
                    difference = count / self.OutgoingBidsCount - \
                                 self.IncomingValueAppeareances[issue][value] / self.CountdownLength

                    averageDistance += (1. / len(self.preference.issues)) * (1. / len(issue.values)) * \
                                       (1 - difference * difference)

        if averageDistance > self.PreviousAverageDistance:
            self.Noise += 0.05
        elif self.BestEverOpponentBidUtil < self.PreviousCountdownOpponentBestBidUtil or \
                self.WorstOpponentBidEvaluatedOpponentUtil < self.PrevWorstOpponentBidEvaluatedOpponentUtil:
            self.Noise += self.NoiseDecreaseRate
        else:
            self.Noise -= self.NoiseDecreaseRate

            if self.PrevRoundWorstOpponentBidEvaluatedOpponentUtil > self.WorstOpponentBidEvaluatedOpponentUtil * 1.2:
                self.Noise -= self.NoiseDecreaseRate

            if averageDistance * 1.1 < self.PreviousAverageDistance:
                self.Noise -= self.NoiseDecreaseRate

        self.Noise = min(max(self.Noise, 0.), 1.)

        self.PreviousAverageDistance = averageDistance
        self.CountdownToStatisticsRefreshing = self.CountdownLength
        self.PreviousCountdownOpponentBestBidUtil = self.BestEverOpponentBidUtil
        self.PrevRoundWorstOpponentBidEvaluatedOpponentUtil = 1.
        self.PrevWorstOpponentBidEvaluatedOpponentUtil = self.WorstOpponentBidEvaluatedOpponentUtil
        self.IncomingValueAppeareances = {issue: {} for issue in self.preference.issues}

    def FilterBids(self, desiredResultEntries: int, t: float):
        """
            Keep the bids whose estimated opponent utilities are close to the best one (at least 84%), starting from
            the bid with the highest utility. The bids are kept if too few bids remain.

            :param desiredResultEntries: Desired number of the bids
            :param t: Current negotiation time
            :return: Nothing
        """
        # The original does not filter after 0.94 of the time (a single bid remains, so the bids are kept)
        if t >= 0.94:
            return

        utilities = sorted(self.Bids.keys(), reverse=True)

        bestBid = self.Bids[utilities[0]]
        bestOpponentUtility = self.EvaluateOpponentUtility(bestBid)
        filteredBids = {utilities[0]: bestBid}

        for key in utilities[1:]:
            bid = self.Bids[key]
            utility = self.preference.get_utility(bid)
            opponentUtility = self.EvaluateOpponentUtility(bid)

            if opponentUtility >= bestOpponentUtility * 0.84:
                filteredBids[utility] = bid

                if opponentUtility > bestOpponentUtility:
                    bestOpponentUtility = opponentUtility

        if len(filteredBids) < desiredResultEntries // 10 or len(filteredBids) < 20:
            return

        self.Bids = filteredBids
        self.BidUtilities = sorted(filteredBids.keys())

    def GenerateBidWithAtleastUtilityOf(self, utility: float) -> Bid:
        """
            The bid with the lowest utility which is at least the given utility.

            :param utility: Minimum utility
            :return: Bid to offer
        """
        index = bisect.bisect_left(self.BidUtilities, utility)

        if index == len(self.BidUtilities):
            return self.maxBid

        return self.Bids[self.BidUtilities[index]]
