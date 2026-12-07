import json
import math
import os
import random
from typing import List, Dict, Optional
import nenv
from nenv.utils import reservation_floor


class Rubick(nenv.AbstractAgent):
    """
        **Rubick by Okan Tunalı**:
            Rubick Agent is a time-based conceder with a randomized *Boulware* pace. Its target utility, the lower bound
            of its offers and acceptance, is the highest utility received from the opponent. It offers bids above the
            target utility with the most common values in the opponent's offers (i.e., frequency-based opponent
            model). With learning, the highest utility offered by the opponent in the previous negotiations raises its
            target utility. [Aydogan2021]_

            Rubick Agent is a complex time-based conceder enriched by derivations of well studied heuristics in
            automated negotiation field. The main component of the agent is the target utility, which is actually
            lower boundary in the bid generation and in acceptance condition. If the history is not available yet,
            target utility is initialized as the utility of the first received bid and updated to the highest utility
            received from any of the opponent parties. On the other hand, if it detects a negotiation history with the
            same opponents, it sets the lower bound to be the highest utility ever received throughout the negotiation;
            thinking that the opponents will be designed in a myopic way. Both bid generation and acceptance strategies
            include randomness; they follow a *Boulware* strategy but the pace of concession is randomized. Technically,
            they sample from one-sided Gaussian distributions whose standard deviation increase over time, increasing
            the likelihood of sending bids close to lower boundary. The opponent model resolves the bids into issue
            evaluation values and considering their occurrence frequencies, searches forbids that holds the target
            utility requirements while having the most common values. That is, it employs a frequency-based opponent
            modeling. Finally, the model keeps a list of bids accepted by only one of the opponents in the previous
            negotiations, which is sorted according to the gained utility by the Rubick agent. Elements of this list
            is used in bid generation only if there is almost no time left.

        ANAC 2017 individual utility category third place.

        **Learning**: As the persistent data of Genius (*StandardInfoList*), Rubick saves the offers of each negotiation
        (the party and its own utility of each offer) for its preference profile (i.e.,
        *<storage_dir>/history_<domain folder>_<profile>.json*). In the next negotiations with this profile, it analyzes
        the previous negotiations whose first offers are made by the same parties in the same order (as in the original,
        the offers before a mismatch are also analyzed), and takes the highest utility offered by the opponent as its
        acceptance limit. If the history is available, its target utility is between 90% of the highest of the maximum
        received utility and the acceptance limit, and 1. Without learning (or history), it is between the maximum
        received utility (at least 0.8) and 1.

        *Note*: The original is a multilateral agent which checks the first three offers (one for each party); the
        first two offers are checked in a bilateral negotiation. The parties are ordered by their turns as the party
        IDs in Genius. The opponent is called *Opponent* without learning or in a self-negotiation.

        .. [Aydogan2021] Reyhan Aydoğan, Katsuhide Fujita, Tim Baarslag, Catholijn M. Jonker, and Takayuki Ito. ANAC 2017: Repeated multilateral negotiation league. In Advances in Auto- mated Negotiations, pages 101–115, Singapore, 2021. Springer Singapore.
    """
    lastReceivedBid: nenv.Bid                   #: Last received bid
    history: List[dict]                         #: Previous negotiation sessions with the profile, each with the offers
    offers: List[list]                          #: Offers of this session as [party name, own utility]
    opponentPartyName: str                      #: Name of the opponent party
    historyPath: Optional[str]                  #: File of the history in the storage, None without learning
    parties: List[str]                          #: List of party names
    histOpp0: List[List[float]]                 #: History of opponent0
    histOpp1: List[List[float]]                 #: History of opponent1
    isHistoryAnalyzed: bool                     #: Check if the previous history is analyzed, or not
    numberOfReceivedOffer: int                  #: The number of received bids
    profileOrder: List[int]                     #: List of party ids
    opponentNames: List[str]                    #: List of opponent names
    acceptanceLimits: List[float]               #: Decided acceptance limits
    maxReceivedBidutil: float                   #: Maximum utility of the received bid
    lastpartyname: str                          #: The name of last opponent
    bestAcceptedBids: List[nenv.Bid]            #: List of best accepted bids
    threshold: float                            #: Reservation value

    frequentValuesList0: List[Dict[str, int]]   #: Frequencies of values for opponent0
    frequentValuesList1: List[Dict[str, int]]   #: Frequencies of values for opponent1

    opp0bag: List[str]                          #: Bag of values for opponent0
    opp1bag: List[str]                          #: Bag of values for opponent1

    @property
    def name(self) -> str:
        return "RubickAgent"

    def initiate(self, opponent_name: Optional[str]):
        # Default values
        self.parties = []
        self.history = []
        self.histOpp0 = []
        self.histOpp1 = []
        self.isHistoryAnalyzed = False
        self.numberOfReceivedOffer = 0
        self.profileOrder = []
        self.opponentNames = ["", ""]
        self.acceptanceLimits = [0., 0.]
        self.lastpartyname = ""
        self.bestAcceptedBids = []
        self.threshold = self.preference.reservation_value
        self.maxReceivedBidutil = self.threshold

        self.frequentValuesList0 = []
        self.frequentValuesList1 = []

        self.opp0bag = []
        self.opp1bag = []

        self.offers = []
        self.historyPath = None
        self.opponentPartyName = "Opponent"

        if self.storage_dir is not None and opponent_name is not None:  # Learning is enabled
            if opponent_name != self.name:  # Both parties have the same name in a self-negotiation
                self.opponentPartyName = opponent_name

            profile = os.path.splitext(os.path.basename(self.preference.profile_json_path))[0]
            domain = os.path.basename(os.path.dirname(os.path.abspath(self.preference.profile_json_path)))
            self.historyPath = os.path.join(self.storage_dir, f"history_{domain}_{profile}.json")

            if os.path.isfile(self.historyPath):
                with open(self.historyPath, "r") as f:
                    self.history = json.load(f)

        # Add the agent itself to the party list as in the original implementation
        self.sortPartyProfiles(self.name)

        # Initiate opponent model
        self.initializeOpponentModelling()

    def initializeOpponentModelling(self):
        """
            This agent applies a frequentist opponent model approach for each opponent agents. This method initiates
            the opponent models.

            :return: Nothing
        """
        issueSize = len(self.preference.issues)

        for i in range(issueSize):
            self.frequentValuesList0.append({})
            self.frequentValuesList1.append({})

            issuecnt = 0

            for issue in self.preference.issues:
                if issuecnt == i:
                    for value in issue.values:
                        self.frequentValuesList0[i][value] = 0
                        self.frequentValuesList1[i][value] = 0

                issuecnt += 1

    def receive_offer(self, bid: nenv.Bid, t: float):
        self.lastReceivedBid = bid.copy()
        self.offers.append([self.opponentPartyName, bid.utility])

        # Update maximum received utility
        if self.maxReceivedBidutil < self.preference.get_utility(self.lastReceivedBid):
            self.maxReceivedBidutil = self.preference.get_utility(self.lastReceivedBid) * 0.95

        self.numberOfReceivedOffer += 1

        self.lastpartyname = self.opponentPartyName

        # Update opponent model
        self.BidResolver(self.lastReceivedBid, self.opponentPartyName)

        if self.opponentPartyName not in self.parties:
            self.sortPartyProfiles(self.opponentPartyName)

        if len(self.parties) >= 2 and len(self.history) != 0 and not self.isHistoryAnalyzed:
            self.analyzeHistory()

    @reservation_floor
    def act(self, t: float) -> nenv.Action:
        decisiveUtil = self.checkAcceptance(t)

        if self.can_accept() and decisiveUtil == -1:
            return self.accept_action

        bid = self.generateBid(decisiveUtil, t)

        self.offers.append([self.name, self.preference.get_utility(bid)])

        return nenv.Offer(bid)

    def terminate(self, is_accepted: bool, opponent_name: Optional[str], t: float):
        if self.historyPath is None:  # Learning is disabled
            return

        self.history.append({"utilities": self.offers})

        with open(self.historyPath, "w") as f:
            json.dump(self.history, f, indent=2)

    def takeTheChange(self, maxReceived: float) -> float:
        """
            This method randomly selects a power value based on the maximum received utility.

            :param maxReceived: Maximum received utility
            :return: Power value
        """
        pow = 1
        chance = random.random()

        if chance > 0.95 + 0.05 * maxReceived:
            pow = 2
        elif chance > 0.93 + 0.07 * maxReceived:
            pow = 3
        else:
            pow = 10

        return pow

    def checkAcceptance(self, t: float) -> int:
        """
            This method applies acceptance strategy which is a Time-Based approach.

            :param t: Current negotiation time
            :return: -1: Acceptable, Otherwise: Unacceptable
        """
        pow = self.takeTheChange(self.maxReceivedBidutil)

        # Get a random target utility
        targetUtil = 1 - (math.pow(t, pow) * abs(random.gauss(0, 1) / 3.))

        if self.numberOfReceivedOffer < 2:  # Do not accept in first two rounds
            return 1
        elif len(self.history) != 0:
            upperLimit = self.maxReceivedBidutil

            for du in self.acceptanceLimits:
                if upperLimit < du:
                    upperLimit = du

            upperLimit *= 0.9
            pow = self.takeTheChange(upperLimit)

            targetUtil = 1 - (math.pow(t, pow) * abs(random.gauss(0, 1) / 3.))
            targetUtil = upperLimit + (1 - upperLimit) * targetUtil
        else:
            if self.maxReceivedBidutil < 0.8:
                self.maxReceivedBidutil = 0.8

            targetUtil = self.maxReceivedBidutil + (1 - self.maxReceivedBidutil) * targetUtil

        if self.preference.get_utility(self.lastReceivedBid) > targetUtil or t > 0.999:  # Acceptance conditions
            return -1

        return targetUtil

    def generateBid(self, targetUtil: float, t: float) -> nenv.Bid:
        """
            This method makes an offer based on the given target utility.

            :param targetUtil: Target utility
            :param t: Current negotiation time
            :return: Bid
        """
        if t > 0.995 and len(self.bestAcceptedBids) != 0:  # Near to deadline
            s = len(self.bestAcceptedBids)

            if s > 3:
                s = 3

            ind = random.randint(0, s - 1)
            return self.bestAcceptedBids[ind]

        bid = None

        if self.checkSearchable():  # Search a bid which is beneficial for both agents
            bid = self.searchCandidateBids(targetUtil)

        if bid is None:  # If we cannot find any bid
            return self.preference.get_bid_at(targetUtil)

        return bid

    def checkSearchable(self) -> bool:
        """
            For search a bid, the bags of the opponent must not be empty.

            :return: Check for conditions
        """

        # For bilateral: only check opp0bag
        # For multilateral: check both bags
        if len(self.opp0bag) > 0:
            if len(self.opp1bag) > 0:
                # Multilateral: both bags must have same length
                return len(self.opp0bag) == len(self.opp1bag)
            else:
                # Bilateral: only opp0bag needed
                return True

        return False

    def searchCandidateBids(self, targetUtil: float) -> Optional[nenv.Bid]:
        """
            This method tries to find a bid which not only is beneficial for both opponents but also has a higher
            utility than the given target utility.

            :param targetUtil: Target utility
            :return: Selected bid
        """
        bu = 0.
        valu = None

        intersection = []
        candidateBids = []

        for bid in self.preference.bids:
            bu = bid.utility

            if bu >= targetUtil:  # The selected bid must have a higher utility value than the target utility.
                score = 0

                # Count intersection values
                for isn, issue in enumerate(bid.content.keys()):
                    valu = bid[issue]

                    if valu == self.opp0bag[isn]:
                        score += 1
                    if len(self.opp1bag) > 0 and valu == self.opp1bag[isn]:
                        score += 1

                intersection.append(score)
                candidateBids.append(bid.copy())
            else:
                break

        maxIdx = -1
        maxVal = -1
        for i in range(len(intersection)):
            if maxVal < intersection[i]:
                maxVal = intersection[i]
                maxIdx = i

        if len(candidateBids) > 0:
            return candidateBids[maxIdx]

        return None  # Cannot find

    def BidResolver(self, bid: nenv.Bid, partyname: str):
        """
            This method updates the opponent model.

            :param bid: Received bid
            :param partyname: Name of the opponent
            :return: Nothing
        """
        valu = None

        if partyname == self.opponentNames[0]:
            for issue in bid.content.keys():
                valu = bid[issue]
                isn = self.preference.issues.index(issue)
                self.frequentValuesList0[isn][valu] += 1
        elif partyname == self.opponentNames[1]:
            for issue in bid.content.keys():
                valu = bid[issue]
                isn = self.preference.issues.index(issue)
                self.frequentValuesList1[isn][valu] += 1

        if self.numberOfReceivedOffer > 2:
            self.extractOpponentPreferences()

    def extractOpponentPreferences(self):
        """
            This method extracts a common preferences from the estimated value weights of the opponents.

            :return: Nothing
        """
        opp0priors = []
        opp1priors = []

        self.opp0bag = []
        self.opp1bag = []

        medianEvalValues0 = []
        medianEvalValues1 = []

        for i in range(len(self.frequentValuesList0)):
            medianEvalValues0.append(self.median(self.frequentValuesList0[i]))
            medianEvalValues1.append(self.median(self.frequentValuesList1[i]))

        for i in range(len(self.frequentValuesList0)):
            opp0priors = []
            opp1priors = []
            for val in self.frequentValuesList0[i].keys():
                if self.frequentValuesList0[i][val] >= medianEvalValues0[i]:
                    opp0priors.append(val)

            if len(opp0priors) > 0:
                self.opp0bag.append(random.choice(opp0priors))

            for val in self.frequentValuesList1[i].keys():
                if self.frequentValuesList1[i][val] >= medianEvalValues1[i]:
                    opp1priors.append(val)

            if len(opp1priors) > 0:
                self.opp1bag.append(random.choice(opp1priors))

    def median(self, fvl: dict) -> float:
        """
            This method finds the median value

            :param fvl: Frequencies of values in an issue.
            :return: Median value
        """
        valFreqs = [v for v in fvl.values()]

        valFreqs.sort()

        middle = len(valFreqs) // 2

        if len(valFreqs) % 2 == 1:
            return valFreqs[middle]
        else:
            return (valFreqs[middle - 1] + valFreqs[middle]) / 2.

    def analyzeHistory(self):
        """
            This method analyzes the previous negotiations (from older to recent). The highest utility offered by each
            opponent becomes its acceptance limit. A negotiation whose first offers are not made by the same parties in
            the same order is skipped from the mismatching offer.

            :return: Nothing
        """
        self.isHistoryAnalyzed = True

        for info in self.history:
            for cnt, (partyname, util) in enumerate(info["utilities"]):
                if cnt < len(self.parties) and partyname != self.parties[cnt]:  # History does not match
                    break

                if partyname == self.opponentNames[0]:
                    self.acceptanceLimits[0] = max(self.acceptanceLimits[0], util)
                elif partyname == self.opponentNames[1]:
                    self.acceptanceLimits[1] = max(self.acceptanceLimits[1], util)

    def sortPartyProfiles(self, partyID: str):
        """
            This method adds a party in the order of the turns, as the party IDs in Genius. The opponent is placed first
            if it made an offer before the agent.

            :param partyID: Name of the party
            :return: Nothing
        """
        if partyID != self.name and not any(party == self.name for party, _ in self.offers):
            self.parties.insert(0, partyID)  # The opponent starts the negotiation
        else:
            self.parties.append(partyID)

        self.profileOrder = list(range(len(self.parties)))

        # Opponent names are the parties except the agent itself
        p = 0
        for party in self.parties:
            if party != self.name:
                self.opponentNames[p] = party
                p += 1
