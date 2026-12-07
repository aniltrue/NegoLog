import random
from typing import Dict, Optional

import nenv
from nenv import Action, Bid, Issue
from nenv.utils import reservation_floor


class Nozomi(nenv.AbstractAgent):
    """
        **Nozomi**:
            Nozomi changes its previous offer value by value, keeping its offers above a *maximum compromise utility*
            which decreases depending on the opponent's concession. In each round, it compromises, keeps its offer,
            approaches the opponent's offer or restores a previous offer. [Baarslag2012]_

            It decides one of these four moves depending on the time, the utility gap with the opponent's offer and
            both sides' concessions:

            - **Compromise**: Lower one issue to the next best value.
            - **Keep**: Repeat the previous offer.
            - **Approach**: Move the values towards the opponent's offer while keeping the utility as high as possible.
            - **Restore**: Offer the bid which is the closest to the best received bid among its own offers.

            The offers are kept in a utility window above its *maximum compromise utility*, which decreases depending on
            the opponent's concession. The acceptance depends on the time and the similarity of the received offer to
            its own offers.

        ANAC 2010 third place.

        .. [Baarslag2012] Baarslag, T., Hindriks, K., Jonker, C., Kraus, S., Lin, R. (2012). The First Automated Negotiating Agents Competition (ANAC 2010). In: Ito, T., Zhang, M., Robu, V., Fatima, S., Matsuo, T. (eds) New Trends in Agent-Based Complex Automated Negotiations. Studies in Computational Intelligence, vol 383. Springer, Berlin, Heidelberg. <https://doi.org/10.1007/978-3-642-24696-8_7>
    """

    maxUtilityBid: Bid                          #: The bid with the maximum utility
    maxUtility: float                           #: The maximum utility
    prevBid: Bid                                #: My previous offer
    restoreBid: Bid                             #: My offer which is the closest to the best received bid
    minGap: float                               #: The distance of the restore bid to the best received bid
    prevPartnerBid: Optional[Bid]               #: The previous received bid
    maxUtilityPartnerBid: Optional[Bid]         #: The best received bid
    maxUtilityOfPartnerBid: float               #: Utility of the best received bid
    maxCompromiseUtility: float                 #: Lower bound of the utility window
    compromise: bool                            #: Whether the agent is in the compromise phase
    updateMaxPartnerUtility: bool               #: Whether the best received bid is updated
    continuousCompromiseBid: int                #: Number of the consecutive compromises
    continuousPartnerCompromiseBid: int         #: Number of the consecutive concessions of the opponent
    continuousKeep: int                         #: Number of the consecutive offers with the same utility
    measureT: int                               #: The next time step (in 3% of the time) to check the compromise
    bidNumber: int                              #: Number of the offers in the current time step
    prevAverageUtility: float                   #: Average utility of my offers in the previous time step
    averageUtility: float                       #: Average utility of my offers in the current time step
    averagePartnerUtility: float                #: Average utility of the received offers in the current time step
    prevAveragePartnerUtility: float            #: Average utility of the received offers in the previous time step
    random100: random.Random                    #: Random object to decide the move
    random200: random.Random                    #: Random object to select an issue

    COMPROMISE = "Compromise"
    KEEP = "Keep"
    APPROACH = "Approach"
    RESTORE = "Restore"

    @property
    def name(self) -> str:
        return "Nozomi"

    def initiate(self, opponent_name: Optional[str]):
        self.maxUtilityBid = self.preference.bids[0]
        self.maxUtility = self.preference.get_utility(self.maxUtilityBid)
        self.prevBid = self.maxUtilityBid
        self.restoreBid = self.maxUtilityBid
        self.minGap = len(self.preference.issues)
        self.prevPartnerBid = None
        self.maxUtilityPartnerBid = None
        self.maxUtilityOfPartnerBid = 0.
        self.maxCompromiseUtility = self.maxUtility * 0.95
        self.compromise = False
        self.updateMaxPartnerUtility = False
        self.continuousCompromiseBid = 0
        self.continuousPartnerCompromiseBid = 0
        self.continuousKeep = 0
        self.measureT = 1
        self.bidNumber = 0
        self.prevAverageUtility = self.maxUtility
        self.averageUtility = 0.
        self.averagePartnerUtility = 0.
        self.prevAveragePartnerUtility = 0.

        # NOTE: Own Random object as in the original implementation. It is seeded by the global random module, which
        # the tournament seeds for each session; thus, the sessions of this agent are reproducible.
        self.random100 = random.Random(random.getrandbits(64))
        self.random200 = random.Random(random.getrandbits(64))

    def receive_offer(self, bid: Bid, t: float):
        pass

    @reservation_floor
    def act(self, t: float) -> Action:
        # Nozomi starts with the best bid
        if not self.can_accept():
            self.prevBid = self.maxUtilityBid

            return nenv.Offer(self.maxUtilityBid)

        partnerBid = self.last_received_bids[-1]

        if self.isAccept(partnerBid, t):
            action = self.accept_action
        else:
            action = self.chooseBidAction(partnerBid, t)

        self.prevPartnerBid = partnerBid

        return action

    def evaluation(self, bid: Bid, issue: Issue) -> float:
        """
            The evaluation of the value of the bid under the issue.

            :param bid: Target bid
            :param issue: Target issue
            :return: Evaluation of the value
        """
        return self.preference.value_weights[issue][bid[issue]]

    def make_bid(self, values: Dict[Issue, str]) -> Bid:
        """
            Create a bid with its utility.

            :param values: Values of the bid
            :return: The bid
        """
        bid = Bid(dict(values))
        bid.utility = self.preference.get_utility(bid)

        return bid

    def chooseBidAction(self, partnerBid: Bid, t: float) -> Action:
        """
            Select the bid to offer.

            :param partnerBid: Received bid
            :param t: Current negotiation time
            :return: Offer
        """
        # Offer the best bid in the first round
        if self.prevPartnerBid is None:
            self.maxUtilityPartnerBid = partnerBid
            self.maxUtilityOfPartnerBid = self.preference.get_utility(partnerBid)
            self.prevBid = self.maxUtilityBid

            return nenv.Offer(self.maxUtilityBid)

        self.bidNumber += 1

        prevPartnerUtility = self.preference.get_utility(self.prevPartnerBid)
        offeredUtility = self.preference.get_utility(partnerBid)

        self.averagePartnerUtility += offeredUtility

        # Consecutive concessions of the opponent (negative for consecutive increases)
        if offeredUtility < prevPartnerUtility:
            if self.continuousPartnerCompromiseBid < 0:
                self.continuousPartnerCompromiseBid = 0

            self.continuousPartnerCompromiseBid += 1
        elif offeredUtility > prevPartnerUtility:
            if self.continuousPartnerCompromiseBid > 0:
                self.continuousPartnerCompromiseBid = 0

            self.continuousPartnerCompromiseBid -= 1
        else:
            self.continuousPartnerCompromiseBid = 0

        time = t * 100

        # Update the utility window
        if self.maxUtilityOfPartnerBid > self.maxCompromiseUtility:
            self.maxCompromiseUtility = self.maxUtilityOfPartnerBid

        if time > 90 and self.maxCompromiseUtility - self.maxUtilityOfPartnerBid < 0.1:
            self.maxCompromiseUtility = (self.maxCompromiseUtility * 7 + self.maxUtilityOfPartnerBid * 3) / 10

        if self.maxCompromiseUtility > self.maxUtility * 0.95:
            self.maxCompromiseUtility = self.maxUtility * 0.95

        upperUtility = self.maxCompromiseUtility * 105 / 95

        nextBid = self.prevBid
        bidType = self.chooseBidType(partnerBid, t)

        if bidType == self.RESTORE:
            nextBid = self.restoreBid
        elif bidType == self.APPROACH:
            nextBid = self.getApproachBid(partnerBid)

            if nextBid.utility < self.maxCompromiseUtility or nextBid.utility > upperUtility:
                nextBid = self.getBetweenBid(nextBid, partnerBid, self.maxCompromiseUtility, upperUtility)
        elif bidType == self.COMPROMISE:
            nextBid = self.getCompromiseBid(partnerBid)

            if nextBid.utility < self.maxCompromiseUtility:
                nextBid = self.getBetweenBid(nextBid, partnerBid, self.maxCompromiseUtility, upperUtility)

            if self.continuousCompromiseBid < 0:
                self.continuousCompromiseBid = 0

            self.continuousCompromiseBid += 1
        elif bidType == self.KEEP:
            nextBid = self.prevBid
            self.continuousCompromiseBid = int(self.continuousCompromiseBid / 2)

        # Do not concede too much in a round
        if nextBid.utility <= self.prevBid.utility / 2:
            nextBid = self.getApproachBid(partnerBid)

            if nextBid.utility < self.maxCompromiseUtility or nextBid.utility > upperUtility:
                nextBid = self.getBetweenBid(nextBid, partnerBid, self.maxCompromiseUtility, upperUtility)

        if ((nextBid.utility < self.maxCompromiseUtility or nextBid.utility > upperUtility) and
            self.continuousKeep < 20) or nextBid.utility <= self.prevBid.utility / 2 or \
                nextBid.utility < self.maxUtilityOfPartnerBid:
            nextBid = self.restoreBid

        self.averageUtility += nextBid.utility

        if self.continuousKeep <= 0:
            self.updateRestoreBid(nextBid)

        # Check the concessions in each 3% of the time
        if time > self.measureT * 3:
            self.checkCompromise(time)

            self.averageUtility = 0.
            self.averagePartnerUtility = 0.
            self.bidNumber = 1
            self.measureT += 1

        if nextBid.utility == self.prevBid.utility:
            self.continuousKeep += 1
        else:
            self.continuousKeep = 0

        if self.continuousKeep > 30 and time > 90:
            self.maxCompromiseUtility *= 0.99
            self.continuousKeep = 0

        self.prevBid = nextBid

        return nenv.Offer(nextBid)

    def checkCompromise(self, time: float):
        """
            Update the maximum compromise utility depending on the concessions of both sides.

            :param time: Current negotiation time (in percentage)
            :return: Nothing
        """
        self.averageUtility /= self.bidNumber
        self.averagePartnerUtility /= self.bidNumber

        diff = self.prevAverageUtility - self.averageUtility
        partnerDiff = self.averagePartnerUtility - self.prevAveragePartnerUtility

        if self.compromise:
            gap = abs(self.averageUtility - self.averagePartnerUtility)

            if partnerDiff < diff * 0.9 or gap > ((1 - time / 100) ** 2) * 0.9:
                p1 = self.maxCompromiseUtility
                p2 = self.maxCompromiseUtility

                for i in range(95, 101):
                    if self.maxCompromiseUtility * i / 100 > self.maxUtilityOfPartnerBid:
                        p1 = self.maxCompromiseUtility * i / 100
                        break

                for i in range(10, 1000):
                    if self.maxCompromiseUtility - gap / i > self.maxUtilityOfPartnerBid:
                        p2 = self.maxCompromiseUtility - gap / i
                        break

                self.maxCompromiseUtility = (p1 + p2) / 2
                self.prevAverageUtility = self.averageUtility
                self.compromise = False
        elif partnerDiff > diff * 0.9 or (time > 50 and self.updateMaxPartnerUtility):
            self.prevAveragePartnerUtility = self.averagePartnerUtility
            self.compromise = True

        self.updateMaxPartnerUtility = False

    def chooseBidType(self, partnerBid: Bid, t: float) -> str:
        """
            Decide the move.

            :param partnerBid: Received bid
            :param t: Current negotiation time
            :return: Bid type
        """
        prevUtility = self.prevBid.utility
        offeredUtility = self.preference.get_utility(partnerBid)

        if abs(prevUtility - offeredUtility) < 0.05:
            return self.APPROACH

        # The original compares the previous average utility with itself
        if abs(self.prevAverageUtility - self.prevAverageUtility) < 0.1 and t > 0.8:
            return self.APPROACH

        if self.random100.randrange(20) <= 0:
            return self.RESTORE

        approachBorder = 5

        if t > 0.9:
            approachBorder = int(t * 100 / 10 + 0.5)  # Java Math.round

        if self.random100.randrange(20) <= approachBorder:
            return self.RESTORE

        if prevUtility > self.maxCompromiseUtility * 105 / 95:
            return self.COMPROMISE

        if self.continuousKeep > 20 and t > 0.6 and self.random100.random() > 0.6:
            return self.APPROACH

        r = self.random100.random()
        compromiseProbability = self.getCompromiseProbability()

        if r < compromiseProbability:
            return self.COMPROMISE

        if r < self.getKeepProbability(compromiseProbability, t) + compromiseProbability:
            return self.KEEP

        return self.RESTORE

    def getCompromiseProbability(self) -> float:
        """
            Probability to compromise.

            :return: Compromise probability
        """
        prevUtility = self.prevBid.utility
        prevPartnerUtility = self.preference.get_utility(self.prevPartnerBid)

        compromiseDegree = prevUtility / self.maxUtility
        partnerCompromiseDegree = 1 - prevPartnerUtility / self.maxUtility
        continuousRatio = (self.continuousCompromiseBid + abs(self.continuousPartnerCompromiseBid) + 0.001) / 2
        ratioUtilityToMaxUtility = prevUtility / (self.maxUtility * 0.9)

        compromiseProbability = (compromiseDegree + partnerCompromiseDegree) / 2
        compromiseProbability /= 1 + continuousRatio / 8
        compromiseProbability *= ratioUtilityToMaxUtility

        return compromiseProbability

    def getKeepProbability(self, compromiseProbability: float, t: float) -> float:
        """
            Probability to keep the previous offer.

            :param compromiseProbability: Compromise probability
            :param t: Current negotiation time
            :return: Keep probability
        """
        keepProbability = 1 - compromiseProbability

        prevUtility = self.prevBid.utility
        prevPartnerUtility = self.preference.get_utility(self.prevPartnerBid)
        ratioUtilityToMaxUtility = prevUtility / (self.maxUtility * 0.8)

        if prevUtility > prevPartnerUtility:
            keepProbability *= (prevUtility - prevPartnerUtility) / self.maxUtility
            keepProbability *= t
            keepProbability *= 1 + abs(self.continuousCompromiseBid) / 4
            keepProbability *= ratioUtilityToMaxUtility
        else:
            keepProbability = 0.

        return keepProbability

    def getCompromiseBid(self, partnerBid: Bid) -> Bid:
        """
            Lower one issue of the previous offer to its next best value. The issue which gives the highest utility
            (lower than the previous utility) is selected.

            :param partnerBid: Received bid
            :return: Compromise bid
        """
        compromiseBid = self.prevBid
        compromiseUtility = 0.
        basicUtility = self.prevBid.utility
        gap = abs(basicUtility - self.preference.get_utility(partnerBid))

        values = {issue: self.prevBid[issue] for issue in self.preference.issues}

        for issue in self.preference.issues:
            # Compromise on the issues which the opponent does not change, or near agreement
            if self.prevPartnerBid[issue] != partnerBid[issue] and gap > 0.05 and self.continuousKeep < 20:
                continue

            if self.prevBid[issue] == partnerBid[issue]:
                continue

            candidate_values = dict(values)
            candidate_values[issue] = self.getCompromiseValue(issue, self.prevBid[issue])

            candidate = self.make_bid(candidate_values)

            if compromiseUtility < candidate.utility < basicUtility:
                compromiseUtility = candidate.utility
                compromiseBid = candidate

        return compromiseBid

    def getCompromiseValue(self, issue: Issue, value: str) -> str:
        """
            The value with the highest evaluation lower than the given value.

            :param issue: Target issue
            :param value: Current value
            :return: Compromise value
        """
        compromiseValue = value
        evaluation = self.preference.value_weights[issue][value]
        maxEvaluation = 0.

        for issue_value in issue.values:
            issue_evaluation = self.preference.value_weights[issue][issue_value]

            if maxEvaluation <= issue_evaluation < evaluation:
                compromiseValue = issue_value
                maxEvaluation = issue_evaluation

        return compromiseValue

    def getBetweenBid(self, basBid: Bid, partnerBid: Bid, minUtility: float, maxUtility: float) -> Bid:
        """
            Change random issues one by one (up to 1000 times) until the utility is in the window.

            :param basBid: Base bid
            :param partnerBid: Received bid
            :param minUtility: Lower bound of the window
            :param maxUtility: Upper bound of the window
            :return: The bid in the window, or the base bid
        """
        betweenBid = basBid
        values = {issue: basBid[issue] for issue in self.preference.issues}
        utility = basBid.utility

        for _ in range(1000):
            issue = self.preference.issues[self.random200.randrange(len(self.preference.issues))]

            if self.prevBid[issue] == partnerBid[issue]:
                continue

            if utility > maxUtility:
                values[issue] = self.getLowerValue(issue, values[issue])
            else:
                values[issue] = self.getHigherValue(issue, values[issue])

            bid = self.make_bid(values)
            utility = bid.utility

            if minUtility < utility < maxUtility:
                betweenBid = bid
                break

        return betweenBid

    def getHigherValue(self, issue: Issue, value: str) -> str:
        """
            The value with the lowest evaluation higher than the given value (the best value if there is no such value).

            :param issue: Target issue
            :param value: Current value
            :return: Higher value
        """
        weights = self.preference.value_weights[issue]
        evaluation = weights[value]

        higherValue = max(issue.values, key=lambda issue_value: weights[issue_value])
        higherEvaluation = weights[higherValue]

        for issue_value in issue.values:
            if evaluation < weights[issue_value] < higherEvaluation:
                higherValue = issue_value
                higherEvaluation = weights[issue_value]

        return higherValue

    def getLowerValue(self, issue: Issue, value: str) -> str:
        """
            The value with the highest evaluation lower than the given value (the worst value if there is no such value).

            :param issue: Target issue
            :param value: Current value
            :return: Lower value
        """
        weights = self.preference.value_weights[issue]
        evaluation = weights[value]

        lowerValue = min(issue.values, key=lambda issue_value: weights[issue_value])
        lowerEvaluation = weights[lowerValue]

        for issue_value in issue.values:
            if lowerEvaluation < weights[issue_value] < evaluation:
                lowerValue = issue_value
                lowerEvaluation = weights[issue_value]

        return lowerValue

    def getApproachBid(self, partnerBid: Bid) -> Bid:
        """
            Move the values of the previous offer towards the received bid, one issue at a time, as long as the utility
            does not decrease.

            :param partnerBid: Received bid
            :return: Approach bid
        """
        approachBid = self.prevBid
        values = {issue: self.prevBid[issue] for issue in self.preference.issues}
        bestValues = values
        bestUtility = 0.

        for issue in self.preference.issues:
            if self.prevBid[issue] == partnerBid[issue]:
                continue

            candidate_values = dict(values)
            candidate_values[issue] = self.getApproachValue(issue, self.prevBid[issue], partnerBid[issue])

            candidate = self.make_bid(candidate_values)

            if candidate.utility > bestUtility:
                bestUtility = candidate.utility
                approachBid = candidate
                bestValues = candidate_values

        while True:
            bestUtility = 0.
            nextValues = dict(bestValues)

            for issue in self.preference.issues:
                if self.prevBid[issue] == partnerBid[issue]:
                    continue

                candidate_values = dict(bestValues)
                candidate_values[issue] = self.getApproachValue(issue, self.prevBid[issue], partnerBid[issue])

                utility = self.preference.get_utility(self.make_bid(candidate_values))

                if utility > bestUtility:
                    nextValues = candidate_values
                    bestUtility = utility

            if bestUtility >= approachBid.utility and nextValues != bestValues:
                approachBid = self.make_bid(nextValues)
                bestValues = nextValues
            else:
                return approachBid

    @staticmethod
    def getApproachValue(issue: Issue, myValue: str, partnerValue: str) -> str:
        """
            The neighbor value (in the order of the values) of my value towards the opponent's value.

            :param issue: Target issue
            :param myValue: My value
            :param partnerValue: Opponent's value
            :return: Approach value
        """
        checkMyValue = False
        checkPartnerValue = False
        approachValue = None

        for value in issue.values:
            if checkMyValue:
                return value

            if value == myValue:
                if checkPartnerValue:
                    return approachValue

                checkMyValue = True

            if value == partnerValue:
                if checkMyValue:
                    return value

                checkPartnerValue = True

            approachValue = value

        return approachValue

    def updateRestoreBid(self, nextBid: Bid):
        """
            The restore bid is my offer which is the closest to the best received bid in terms of the evaluations.

            :param nextBid: My next offer
            :return: Nothing
        """
        gap = sum(abs(self.evaluation(nextBid, issue) - self.evaluation(self.maxUtilityPartnerBid, issue))
                  for issue in self.preference.issues)

        if gap < self.minGap:
            self.restoreBid = nextBid
            self.minGap = gap
        elif gap == self.minGap and nextBid.utility > self.restoreBid.utility:
            self.restoreBid = nextBid

    def isAccept(self, offeredBid: Bid, t: float) -> bool:
        """
            Acceptance strategy depending on the time and the similarity of the received bid to my offers.

            :param offeredBid: Received bid
            :param t: Current negotiation time
            :return: Whether the received bid is accepted
        """
        prevUtility = self.prevBid.utility
        offeredUtility = self.preference.get_utility(offeredBid)

        if offeredUtility > self.maxUtilityOfPartnerBid:
            self.maxUtilityPartnerBid = offeredBid
            self.maxUtilityOfPartnerBid = offeredUtility
            self.updateMaxPartnerUtility = True

        if offeredUtility > self.maxUtility * 0.95 or offeredUtility >= prevUtility:
            return True

        numberOfIssues = len(self.preference.issues)

        # Distance between my previous offer and the received bid
        valueGap = 0.

        for issue in self.preference.issues:
            if self.prevBid[issue] != offeredBid[issue]:
                valueGap += 0.5

            valueGap += abs(self.evaluation(self.prevBid, issue) - self.evaluation(offeredBid, issue)) + 0.5

        valueGap /= 2 * numberOfIssues

        if self.prevPartnerBid is None:
            return False

        if t < 0.5:
            if offeredUtility > self.maxCompromiseUtility and offeredUtility >= self.maxUtilityOfPartnerBid:
                acceptCoefficient = -0.1 * t + 1

                return valueGap < 0.3 and offeredUtility > prevUtility * acceptCoefficient
        elif t < 0.8:
            if offeredUtility > self.maxCompromiseUtility * 0.95 and offeredUtility > self.maxUtilityOfPartnerBid * 0.95:
                acceptCoefficient = -0.16 * (t - 0.5) + 0.95

                return valueGap < 0.35 and offeredUtility > prevUtility * acceptCoefficient
        elif offeredUtility > self.maxCompromiseUtility * 0.9 and offeredUtility > self.maxUtilityOfPartnerBid * 0.95:
            # The original compares the values with the restore bid, and the evaluations with the previous offer
            restoreValueGap = 0.

            for issue in self.preference.issues:
                if self.restoreBid[issue] != offeredBid[issue]:
                    restoreValueGap += 0.5

                restoreValueGap += abs(self.evaluation(self.prevBid, issue) - self.evaluation(offeredBid, issue)) + 0.5

            restoreValueGap /= 2 * numberOfIssues

            threshold = 0.5 if t > 0.9 else 0.4

            return restoreValueGap <= threshold or valueGap <= threshold

        return False
