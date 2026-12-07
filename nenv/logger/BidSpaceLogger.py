from nenv.logger.AbstractLogger import AbstractLogger, Bid, Session, LogRow
from typing import List
from nenv.BidSpace import BidSpace, BidPoint


class BidSpaceLogger(AbstractLogger):
    """
        BidSpaceLogger logs the distances from the Kalai and Nash points in the bid space.
    """
    bidSpace: BidSpace

    def initiate(self):
        self.bidSpace = None

    def before_session_start(self, session: Session) -> List[str]:
        """
            Initiate bid space of the domain of the given session.

            :param session: Current negotiation session
            :return: Empty list
        """
        self.bidSpace = BidSpace(session.agentA.preference, session.agentB.preference)

        return []

    def on_offer(self, agent: str, offer: Bid, time: float, session: Session) -> LogRow:
        return {"Session": {
            "NashDistance": self.bidSpace.nash_distance(offer),
            "KalaiDistance": self.bidSpace.kalai_distance(offer)
        }}

    def on_agreement(self, agent: str, offer: Bid, time: float, session: Session) -> LogRow:
        return {"TournamentResults": {
            "NashDistance": self.bidSpace.nash_distance(offer),
            "KalaiDistance": self.bidSpace.kalai_distance(offer)
        }}

    def on_failure(self, time: float, session: Session) -> LogRow:
        # The reservation bid is the outcome as if it was accepted
        if session.reservation_bid is not None:
            return self.on_agreement("-", session.reservation_bid, time, session)

        return {"TournamentResults": {
            "NashDistance": self.bidSpace.nash_distance(BidPoint(None, session.agentA.preference.reservation_value, session.agentB.preference.reservation_value)),
            "KalaiDistance": self.bidSpace.kalai_distance(BidPoint(None, session.agentA.preference.reservation_value, session.agentB.preference.reservation_value))
        }}
