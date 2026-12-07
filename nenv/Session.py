import time
from typing import Any, Dict, List, Union, Optional, TYPE_CHECKING
from nenv.Action import Accept, Action
from nenv.Agent import AbstractAgent
from nenv.Bid import Bid
from nenv.BidSpace import BidSpace
from nenv.utils.ProcessManager import ProcessManager
from nenv.utils.SessionOps import session_operation
from nenv.utils.LogTable import LogTable, LogRow, LogFormat, DEFAULT_LOG_FORMAT, update

if TYPE_CHECKING:  # AbstractLogger imports Session
    from nenv.logger.AbstractLogger import AbstractLogger


class Session:
    """
        Session class holds the all necessary information about the negotiation session. It conducts the negotiation
        session by calling the corresponding methods.

        **Protocol**:
            The agents aim to reach a joint decision within a limited time through negotiation without fully revealing
            their preferences. The Session class enables the agent to engage in negotiation governed by a predefined
            protocol, specifically the *stacked alternating offer protocol*, a commonly used approach [Aydogan2017]_.
            AgentA initiates the negotiation by making the first offer. AgentB (the second agent) is presented with two
            options: propose a counter-offer or accept AgentA's offer. The turn then returns to AgentA, who can either
            accept the received offer or propose a counter-offer. This turn-taking process continues until an agreement
            is reached or the negotiation deadline expires. If no agreement is reached by the deadline, the reservation
            bid of the domain is the outcome as if it was accepted: each party receives its utility of the reservation
            bid (i.e., its reservation value). Without a reservation bid, both parties receive 0. This negotiation
            protocol ensures a structured and iterative exchange of offers, providing a systematic framework for the
            negotiation process.

            **Note**: The agents know only their own preferences.

        .. [Aydogan2017] Reyhan Aydoğan, David Festen, Koen V. Hindriks, and Catholijn M. Jonker. 2017. Alternating Offers Protocols for Multilateral Negotiation. Springer International Publishing, Cham, 153–167. <https://doi.org/10.1007/978-3-319-51563-2_10>
    """
    agentA: AbstractAgent                   #: AgentA object
    agentB: AbstractAgent                   #: AgentB object
    session_log: LogTable                   #: Session log
    loggers: List["AbstractLogger"]         #: List of Loggers
    round: int                              #: Current negotiation round
    action_history: List[Action]            #: List of Action that the agents have taken
    bidSpace: BidSpace                      #: BidSpace object of the domain
    log_path: str                           #: Session log file path
    log_format: LogFormat                   #: Format of the session log file
    deadline_time: Optional[int]            #: Time-based deadline in terms of seconds
    deadline_round: Optional[int]           #: Round-based deadline in terms of seconds
    last_row: Dict[str, Any]                #: Last row of the log
    start_time: Optional[float]             #: Start time of the negotiation, None if the initiation is not completed
    logger_time: float                      #: Total time (sec) spent for logging, which does not count for the deadline
    process_manager: ProcessManager         #: Process Manager
    time_out: float                         #: Maximum time out for any process
    learning: bool                          #: Whether the agents get the opponent name (i.e., repeated negotiation)

    TIME_OUT_TOLERANCE: float = 5.          #: Tolerance (sec) for an agent to exceed the time-based deadline

    def __init__(self, agentA: AbstractAgent, agentB: AbstractAgent, path: str, deadline_time: Optional[int], deadline_round: Optional[int], loggers: List["AbstractLogger"], log_format: LogFormat = DEFAULT_LOG_FORMAT, learning: bool = False):
        """
            Constructor

            :param agentA: AgentA object
            :param agentB: AgentB object
            :param path: Session log file path
            :param deadline_time: Time-Based deadline in terms of seconds.
            :param deadline_round: Round-based deadline in terms of number of rounds.
            :param loggers: List of logger
            :param log_format: Format of the session log file, *default CSV*
            :param learning: Whether the agents get the opponent name in *initiate* and *terminate*, *default False*
        """

        assert deadline_time is not None or deadline_round is not None, "No deadline type is specified."
        assert deadline_time is None or deadline_time > 0, "Deadline must be positive."
        assert deadline_round is None or deadline_round > 0, "Deadline must be positive."

        self.process_manager = ProcessManager()

        self.agentA = agentA
        self.agentB = agentB

        self.bidSpace = BidSpace(agentA.preference, agentB.preference)

        self.log_path = path
        self.log_format = log_format
        self.deadline_time = deadline_time
        self.deadline_round = deadline_round
        self.last_row = {}
        self.action_history = []
        self.start_time = None  # None until the negotiation starts
        self.logger_time = 0.
        self.round = 0
        self.time_out = min(600, deadline_time) if deadline_time is not None else 600
        self.learning = learning

        namespaces = ["Session"]

        for estimator in self.agentA.estimators:
            namespaces.append(estimator.name)

        self.loggers = loggers

        for logger in self.loggers:
            namespaces.extend(logger.before_session_start(self))

        self.session_log = LogTable(namespaces)

    def opponent_name(self, agent_no: str) -> Optional[str]:
        """
            This method provides the name of the opponent for the agent if learning is enabled.

            :param agent_no: The agent, *'A'* or *'B'*
            :return: Name of the opponent, or None if learning is disabled
        """
        if not self.learning:
            return None

        return self.agentB.name if agent_no == 'A' else self.agentA.name

    def get_time(self) -> float:
        """
            Get the normalized negotiation time.

            **Note**: If mixed deadline is set, the maximum normalized negotiation time will be provided.

            **Note**: The time spent for logging does not count for the time-based deadline.

            :return: Normalized negotiation time
        """

        if self.deadline_time is not None and self.deadline_round is not None:
            t_time = (time.time() - self.start_time - self.logger_time) / self.deadline_time
            t_round = self.round / self.deadline_round

            return max(t_round, t_time)
        elif self.deadline_time is not None:
            return (time.time() - self.start_time - self.logger_time) / self.deadline_time
        elif self.deadline_round is not None:
            return self.round / self.deadline_round
        else:
            raise Exception("No deadline is specified.")

    def get_elapsed_time(self) -> Optional[float]:
        """
            Get the elapsed time since the negotiation started. The time spent for logging is excluded.

            :return: Elapsed time in terms of seconds. None if the initiation could not be completed.
        """
        if self.start_time is None:  # The initiation could not be completed
            return None

        return time.time() - self.start_time - self.logger_time

    def on_offer(self, action: Action, agent_no: str, t: float):
        """
            This method is called when an offer received from an agent.

            :param action: Offer action
            :param agent_no: Who made the offer, *'A'* or *'B'*
            :param t: Negotiation time when received the offer
            :return: Log row for session
        """
        self.action_history.append(action)

        agent1_utility = self.agentA.preference.get_utility(action.bid)
        agent2_utility = self.agentB.preference.get_utility(action.bid)

        row = {
            "Round": self.round,
            "Time": t,
            "Who": agent_no,
            "Action": "Offer" if isinstance(action, Action) else "Accept",
            "AgentAUtility": agent1_utility,
            "AgentBUtility": agent2_utility,
            "ProductScore": agent1_utility * agent2_utility,
            "SocialWelfare": agent1_utility + agent2_utility,
            "BidContent": action.bid,
            "ElapsedTime": self.get_elapsed_time()
        }

        self.session_log.append({"Session": row})

        logger_start_time = time.time()

        if ProcessManager.watchdog is not None:  # Worker process: The session can be replayed from the journal
            ProcessManager.watchdog.log(row)

        # Update each namespace with loggers
        for logger in self.loggers:
            logger_row = logger.on_offer(agent_no, action.bid, t, self)

            self.session_log.update(logger_row)

        self.logger_time += time.time() - logger_start_time

        self.last_row = row

    def on_agreement(self, agent_no: str, action: Accept, t: float) -> LogRow:
        """
            This method is called when an agent accepts.

            :param agent_no: Who accepted, *'A'* or *'B'*
            :param action: Accept action
            :param t: Acceptance time
            :return: Log row for tournament
        """
        self.action_history.append(action)

        agent1_utility = self.agentA.preference.get_utility(action.bid)
        agent2_utility = self.agentB.preference.get_utility(action.bid)

        row = {
            "Round": self.round,
            "Time": t,
            "Who": agent_no,
            "Action": "Accept",
            "AgentAUtility": agent1_utility,
            "AgentBUtility": agent2_utility,
            "ProductScore": agent1_utility * agent2_utility,
            "SocialWelfare": agent1_utility + agent2_utility,
            "BidContent": action.bid,
            "ElapsedTime": self.get_elapsed_time()
        }

        self.session_log.append({"Session": row})

        # Update the Accept row with loggers
        for logger in self.loggers:
            self.session_log.update(logger.on_accept(agent_no, action.bid, t, self))

        self.session_log.save(self.log_path, self.log_format)

        # Terminate

        self._run_process_manager('A', 'Terminate', False, is_accepted=True, opponent_name=self.opponent_name('A'), t=t)
        self._run_process_manager('B', 'Terminate', False, is_accepted=True, opponent_name=self.opponent_name('B'), t=t)

        # Tournament log

        row = {"TournamentResults": {
            "AgentA": self.agentA.name,
            "AgentB": self.agentB.name,
            "Round": self.round,
            "Time": t,
            "NumOffer": self.get_number_of_offers(),
            "Who": agent_no,
            "Result": "Agreement",
            "AgentAUtility": self.last_row["AgentAUtility"],
            "AgentBUtility": self.last_row["AgentBUtility"],
            "ProductScore": self.last_row["ProductScore"],
            "SocialWelfare": self.last_row["SocialWelfare"],
            "BidContent": action.bid,
            "ElapsedTime": self.get_elapsed_time()
        }}

        for logger in self.loggers:
            update(row, logger.on_agreement(agent_no, action.bid, t, self))

        return row

    @property
    def reservation_bid(self) -> Optional[Bid]:
        """
            The reservation bid of the domain, which is the outcome without an agreement. Both profiles of a domain have
            the same reservation bid.

            :return: Reservation bid without utility, or None if it is not defined
        """
        bid = self.agentA.preference.reservation_bid

        return bid.copy_without_utility() if bid is not None else None

    def on_failure(self, t: float) -> LogRow:
        """
            This method is called when the deadline is up without any agreement. The reservation bid is the outcome as
            if it was accepted, i.e., each agent gets its reservation value (0 without a reservation bid).

            :param t: Negotiation time
            :return: Log row for tournament
        """
        self.session_log.save(self.log_path, self.log_format)

        # Terminate

        self._run_process_manager('A', 'Terminate', False, is_accepted=False, opponent_name=self.opponent_name('A'), t=t)
        self._run_process_manager('B', 'Terminate', False, is_accepted=False, opponent_name=self.opponent_name('B'), t=t)

        agentA_utility = self.agentA.preference.reservation_value
        agentB_utility = self.agentB.preference.reservation_value

        # Tournament Log

        row = {"TournamentResults": {
            "AgentA": self.agentA.name,
            "AgentB": self.agentB.name,
            "Round": self.round,
            "Time": t,
            "NumOffer": self.get_number_of_offers(),
            "Who": "-",
            "Result": "Failure",
            "AgentAUtility": agentA_utility,
            "AgentBUtility": agentB_utility,
            "ProductScore": agentA_utility * agentB_utility,
            "SocialWelfare": agentA_utility + agentB_utility,
            "BidContent": self.reservation_bid,
            "ElapsedTime": self.get_elapsed_time()
        }}

        for logger in self.loggers:
            update(row, logger.on_failure(t, self))

        return row

    def on_error(self, agent_no: str, t: float) -> LogRow:
        """
            This method is called when an error occurs. The agent which raises an error will get 0 utility.
            The other agent will get the reservation value, i.e., the reservation bid is the outcome.

            :param agent_no: The agent which raises an error.
            :param t: Negotiation time
            :return: Log row for tournament
        """
        self.session_log.save(self.log_path, self.log_format)

        # Terminate

        self._run_process_manager('A', 'Terminate', False, is_accepted=False, opponent_name=self.opponent_name('A'), t=t)
        self._run_process_manager('B', 'Terminate', False, is_accepted=False, opponent_name=self.opponent_name('B'), t=t)

        agentA_utility = 0.0 if agent_no == 'A' else self.agentA.preference.reservation_value
        agentB_utility = 0.0 if agent_no == 'B' else self.agentB.preference.reservation_value

        # Tournament log

        row = {"TournamentResults": {
            "AgentA": self.agentA.name,
            "AgentB": self.agentB.name,
            "Round": self.round,
            "Time": t,
            "NumOffer": self.get_number_of_offers(),
            "Who": agent_no,
            "Result": "Error",
            "AgentAUtility": agentA_utility,
            "AgentBUtility": agentB_utility,
            "ProductScore": agentA_utility * agentB_utility,
            "SocialWelfare": agentA_utility + agentB_utility,
            "BidContent": self.reservation_bid,
            "ElapsedTime": self.get_elapsed_time()
        }}

        for logger in self.loggers:
            update(row, logger.on_failure(t, self))

        return row

    def on_timed_out(self, agent_no: str, t: float) -> LogRow:
        """
            This method is called when a process of the agent is timed out. The agent which raises an error will get 0
            utility. The other agent will get the reservation value, i.e., the reservation bid is the outcome.

            :param agent_no: The agent which has timed out process
            :param t: Negotiation time
            :return: Log row for tournament
        """
        self.session_log.save(self.log_path, self.log_format)

        # Terminate

        self._run_process_manager('A', 'Terminate', False, is_accepted=False, opponent_name=self.opponent_name('A'), t=t)
        self._run_process_manager('B', 'Terminate', False, is_accepted=False, opponent_name=self.opponent_name('B'), t=t)

        agentA_utility = 0.0 if agent_no == 'A' else self.agentA.preference.reservation_value
        agentB_utility = 0.0 if agent_no == 'B' else self.agentB.preference.reservation_value

        # Tournament log

        row = {"TournamentResults": {
            "AgentA": self.agentA.name,
            "AgentB": self.agentB.name,
            "Round": self.round,
            "Time": t,
            "NumOffer": self.get_number_of_offers(),
            "Who": agent_no,
            "Result": "TimedOut",
            "AgentAUtility": agentA_utility,
            "AgentBUtility": agentB_utility,
            "ProductScore": agentA_utility * agentB_utility,
            "SocialWelfare": agentA_utility + agentB_utility,
            "BidContent": self.reservation_bid,
            "ElapsedTime": self.get_elapsed_time()
        }}

        for logger in self.loggers:
            update(row, logger.on_failure(t, self))

        return row

    def _run_process_manager(self, agent_no: str, process_name: str, call_events: bool = True, **kwargs) -> \
            Union[Dict[str, Any], Action, None]:
        """
            This method calls the corresponding process with the process manager. If any exception is occurred,
            or the initiation process is timed out, this method returns a corresponding tournament log to end the
            negotiation session. Otherwise, it provides the return value of the process.

            :param agent_no: Agent no
            :param process_name: Process name
            :param call_events: If calling on_error or on_timed_out methods, or not
            :param kwargs: Required arguments
            :return: Return value of the process, or corresponding tournament log to end the negotiation
        """

        kwargs["agent"] = self.agentA if agent_no == 'A' else self.agentB
        kwargs["process_name"] = process_name

        time_out = self.time_out

        if self.deadline_time is not None and self.start_time is not None and process_name != 'Terminate':
            # Remaining time of the negotiation with the tolerance
            time_out = min(time_out, self.deadline_time - self.get_elapsed_time() + self.TIME_OUT_TOLERANCE)

        self.process_manager.run(session_operation, time_out, kwargs, agent_no)

        if self.process_manager.has_exception:
            print(
                f"Exception occurs in {self.agentA.name if agent_no == 'A' else self.agentB.name} while {process_name}:")
            print(self.process_manager.exception)

            if call_events:
                return self.on_error(agent_no, kwargs.get('t', 0))
            else:
                return {}
        elif self.process_manager.time_outed:
            print(f"Timed Out: {self.agentA.name if agent_no == 'A' else self.agentB.name} while {process_name}")

            if call_events:
                return self.on_timed_out(agent_no, kwargs.get('t', 0))
            else:
                return {}
        else:
            return self.process_manager.return_val

    def start(self) -> LogRow:
        """
            This method starts the negotiation.

            :return: Log row for tournament
        """

        # print(f"{self.agentA.name} vs. {self.agentB.name} is started.")

        # Initiate agentA
        initiating_result = self._run_process_manager('A', 'Initiate', opponent_name=self.opponent_name('A'))

        if initiating_result:  # If any problem occurs, end the session
            return initiating_result

        # Initiate agentB
        initiating_result = self._run_process_manager('B', 'Initiate', opponent_name=self.opponent_name('B'))

        if initiating_result:  # If any problem occurs, end the session
            return initiating_result

        action = None
        self.round = 0

        # The negotiation starts after the initiation, so the initiate methods do not count for the deadline. If it is
        # None, it means that the initiation could not be completed.
        self.start_time = time.time()

        t = self.get_time()

        while t < 1.:  # Until deadline
            # AgentA
            if self.round > 0:
                receiving_bid_result = self._run_process_manager('A', 'Receive Bid', bid=action.bid, t=t)

                if receiving_bid_result:  # If any problem occurs, end the session
                    return receiving_bid_result

            act_result = self._run_process_manager('A', 'Act', t=t)

            if isinstance(act_result, dict):  # If any problem occurs, end the session
                return act_result
            else:
                action = act_result

            if action is None or not isinstance(action, Action):
                return self.on_error("A", t)

            if isinstance(action, Accept) and self.round == 0:  # Forbidden action
                return self.on_error("A", t)
            if isinstance(action, Accept):
                return self.on_agreement("A", action, t)
            else:
                self.on_offer(action, "A", t)

            # time.sleep(random.random() * 0.09 + 0.01)

            t = self.get_time()

            if t >= 1.:
                return self.on_failure(t)

            # AgentB
            receiving_bid_result = self._run_process_manager('B', 'Receive Bid', bid=action.bid, t=t)

            if receiving_bid_result:  # If any problem occurs, end the session
                return receiving_bid_result

            act_result = self._run_process_manager('B', 'Act', t=t)

            if isinstance(act_result, dict):  # If any problem occurs, end the session
                return act_result
            else:
                action = act_result

            if action is None or not isinstance(action, Action):
                return self.on_error("B", t)

            if isinstance(action, Accept):
                return self.on_agreement("B", action, t)
            else:
                self.on_offer(action, "B", t)

            self.round += 1
            t = self.get_time()

            # time.sleep(random.random() * 0.09 + 0.01)

        return self.on_failure(t)

    def get_number_of_offers(self) -> int:
        """
            This method provides the number of offered bid.

            :return: Number of offers
        """
        counter = 0

        for action in self.action_history:
            if not isinstance(action, Accept):
                counter += 1

        return counter
