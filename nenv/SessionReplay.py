import ast
import json
import math
from typing import Any, Dict, List, Union, Optional, TYPE_CHECKING
from nenv.Action import Accept, Offer, Action
from nenv.Agent import AbstractAgent
from nenv.Bid import Bid
from nenv.Session import Session
from nenv.utils.LogTable import LogTable, LogRow, LogFormat, DEFAULT_LOG_FORMAT

if TYPE_CHECKING:  # AbstractLogger imports Session
    from nenv.logger.AbstractLogger import AbstractLogger


class SessionReplay(Session):
    """
        **Session replay**:
            SessionReplay re-runs a completed negotiation session from its session log without running the agents. The
            actions of the agents are read from the *Session* namespace of the log, while the opponent models and the
            loggers are called as in *Session*. Thus, the session log and the tournament row are regenerated, e.g.,
            after adding a new opponent model or logger.

            The opponent models receive each offer at the time of the next action, as the agents do in *Session*.

            **Note**: The outcomes which cannot be read from the session log (i.e., *Error* and *TimedOut*) are taken
            from the previous tournament row of the session.
    """
    previous_result: Dict[str, Any]         #: Previous tournament row of the session, empty if not available
    elapsed_time: float                     #: Logged elapsed time of the action being replayed

    def __init__(self, agentA: AbstractAgent, agentB: AbstractAgent, path: str, deadline_time: Optional[int],
                 deadline_round: Optional[int], loggers: List["AbstractLogger"],
                 previous_result: Optional[Dict[str, Any]] = None,
                 log_format: LogFormat = DEFAULT_LOG_FORMAT):
        """
            Constructor

            :param agentA: AgentA object
            :param agentB: AgentB object
            :param path: Session log file path to replay and regenerate
            :param deadline_time: Time-Based deadline in terms of seconds.
            :param deadline_round: Round-based deadline in terms of number of rounds.
            :param loggers: List of logger
            :param previous_result: Previous tournament row (i.e., *TournamentResults*) of the session. *Default None*
            :param log_format: Format of the session log file, *default CSV*
        """
        super().__init__(agentA, agentB, path, deadline_time, deadline_round, loggers, log_format)

        self.previous_result = {key: value for key, value in (previous_result or {}).items()
                                if not (isinstance(value, float) and math.isnan(value))}
        self.elapsed_time = 0.

    def get_elapsed_time(self) -> float:
        """
            Get the logged elapsed time instead of the real one.

            :return: Elapsed time in terms of seconds
        """
        return self.elapsed_time

    def _run_process_manager(self, agent_no: str, process_name: str, call_events: bool = True, **kwargs) -> \
            Union[Dict[str, Any], Action, None]:
        """
            The agents are not called in the replay.

            :return: Nothing
        """
        return None

    @staticmethod
    def parse_bid(bid_content: str) -> Bid:
        """
            This method converts the logged bid content into Bid object.

            :param bid_content: Bid content in the session log
            :return: Bid object
        """
        # Current JSON and legacy Python dictionary representations both occur in the logs. Literal parsing does not
        # execute any code.
        try:
            content = json.loads(bid_content)
        except json.JSONDecodeError:
            content = ast.literal_eval(bid_content)

        if not isinstance(content, dict):
            raise ValueError("BidContent must describe an issue-value dictionary.")

        return Bid(content)

    def receive_bid(self, agent_no: str, bid: Bid, t: float):
        """
            This method updates the opponent models of the receiver agent as *AbstractAgent.receive_bid* does.

            :param agent_no: Receiver agent, *'A'* or *'B'*
            :param bid: Received bid
            :param t: Negotiation time when the bid is received
            :return: Nothing
        """
        agent = self.agentA if agent_no == 'A' else self.agentB

        _bid = bid.copy_without_utility()
        _bid.utility = agent.preference.get_utility(_bid)

        agent.last_received_bids.append(_bid)

        for estimator in agent.estimators:
            estimator.update(_bid, t)

    def start(self) -> LogRow:
        """
            This method replays the negotiation from the session log.

            :return: Log row for tournament
        """
        session_log = LogTable.load(self.log_path, self.log_format)
        session_rows = session_log.to_data_frame("Session").to_dict("records") if "Session" in session_log else []

        action = None
        t = 0.

        for row in session_rows:
            self.round = int(row["Round"])
            self.elapsed_time = float(row.get("ElapsedTime", self.elapsed_time))  # Older logs may not have it
            t = float(row["Time"])

            if action is not None:  # The agent receives the last offer before acting
                self.receive_bid(row["Who"], action.bid, t)

            if row["Action"] == "Accept":
                return self.on_agreement(row["Who"], Accept(self.parse_bid(row["BidContent"])), t)

            action = Offer(self.parse_bid(row["BidContent"]))

            self.on_offer(action, row["Who"], t)

            if row["Who"] == 'B':  # The round ends with the offer of AgentB
                self.round += 1

        # Session ended without acceptance
        self.round = int(self.previous_result.get("Round", self.round))
        self.elapsed_time = float(self.previous_result.get("ElapsedTime", self.elapsed_time))
        t = float(self.previous_result.get("Time", max(t, 1.)))

        if self.previous_result.get("Result") == "Error":
            return self.on_error(self.previous_result["Who"], t)

        if self.previous_result.get("Result") == "TimedOut":
            return self.on_timed_out(self.previous_result["Who"], t)

        return self.on_failure(t)
