from typing import List
import numpy as np
from agents.Caduceus2015.UtilFunctions import *
import nenv


class CounterOfferGenerator:
    nashBid: nenv.Bid
    concessionStep: float
    NUMBER_OF_ROUNDS_FOR_CONCESSION: int = 10
    vectorSize: int
    allPossibleBids: List[nenv.Bid]
    bidSpace: np.ndarray

    def __init__(self, nashBid: nenv.Bid, party, concessionStep: float = 0.2):
        self.party = party
        self.nashBid = nashBid
        self.concessionStep = concessionStep
        self.vectorSize = len(nashBid.content)
        self.allPossibleBids = []

        self.calculateAllPossibleBids()

        # The bid space depends only on the own preferences, so it is vectorized once
        if self.party.bidSpaceVectors is None:
            self.party.bidSpaceVectors = self.vectorizeAll()

        self.bidSpace = self.party.bidSpaceVectors

    def getUnitVector(self) -> list:
        maxBid = self.party.preference.bids[0].copy()
        maxBidPoint = self.vectorizeBid(maxBid)

        nashPoint = self.vectorizeBid(self.nashBid)

        unitVector = calculateUnitVector(maxBidPoint, nashPoint)

        return unitVector

    def vectorizeAll(self) -> np.ndarray:
        return np.array([self.vectorizeBid(bid) for bid in self.allPossibleBids])

    def calculateAllPossibleBids(self):
        self.allPossibleBids = self.party.preference.bids

    def vectorizeBid(self, bid: nenv.Bid):
        point = [0. for _ in range(self.vectorSize)]

        issueIndex = 0

        for issue, value in bid:
            point[issueIndex] = self.party.preference.issue_weights[issue] * self.party.preference.value_weights[issue][value]

            issueIndex += 1

        point = normalize(point)
        point = multiply(point, 10)

        return point

    def generateBid(self, concessionRate: float) -> nenv.Bid:
        maxBid = self.party.preference.bids[0].copy()

        maxBidPoint = self.vectorizeBid(maxBid)

        delta = concessionRate
        unitVector = self.getUnitVector()

        concessionDelta = multiply(unitVector, delta)

        concessionPoint = add(maxBidPoint, concessionDelta)

        bid = self.getBidCloseToConcessionPoint(concessionPoint)

        return bid

    def getBidCloseToConcessionPoint(self, concessionPoint: list) -> nenv.Bid:
        maxBid = self.party.preference.bids[0].copy()
        maxBidPoint = self.vectorizeBid(maxBid)

        # Vectorized versions of getEuclideanDistance and equals in UtilFunctions (same calculations)
        distances = np.sqrt(np.power(concessionPoint[-1] - self.bidSpace[:, -1], 2))
        candidates = np.any(self.bidSpace - np.array(maxBidPoint) > 0.1, axis=1)

        # The first bid with the minimum distance (strictly lower than the first bid's distance) among the candidates
        minDistanceIndex = 0

        if np.any(candidates):
            candidate_distances = np.where(candidates, distances, np.inf)
            i = int(np.argmin(candidate_distances))

            if candidate_distances[i] < distances[0]:
                minDistanceIndex = i

        bid = self.allPossibleBids[minDistanceIndex]

        return bid
