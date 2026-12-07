from typing import Any, Dict, List, FrozenSet, Type
from nenv.Session import Session
from nenv.Preference import Bid
from nenv.utils.LogTable import LogTable, LogRow, LogFormat, DEFAULT_LOG_FORMAT, log_extension
from abc import ABC
import os
import pickle


class AbstractLogger(ABC):
    """
        NegoLog provides customizable **Analytics and Visualization Modules** called *logger* for advanced analysis,
        comprehensive logs and statistical graphs. **AbstractLogger** class, employing callback mechanisms, empowers
        researchers and developers to easily implement their own *loggers* within NegoLog.

        **Note**: Each *logger* must be a sub-class of **AbstractLogger** class.

        **Methods & Callbacks**:
            - **initiate**: Use this method to initialize required variables instead of the constructor.
            - **before_session_start**: This callback is invoked before each session starts.
            - **on_offer**: This callback is invoked when an offer is proposed. **Round-based** logs and analysis can be conducted in this method. This method should return logs as a dictionary for *session* log file.
            - **on_accept**: This callback is invoked when an agent accepts an offer (i.e., *Accept* action). This method should return logs as a dictionary for *session* log file.
            - **on_agreement**: This callback is invoked when the negotiation session ends **with** an agreement. This method should return logs as a dictionary for *tournament* log file.
            - **on_failure**: This callback is invoked when the negotiation session ends **without** any agreement (i.e., *Failure*, *Error* or *TimedOut*). This method should return logs as a dictionary for *tournament* log file.
            - **on_session_end**: This callback is invoked after the negotiation session ends. **Session-based** logs and analysis can be conducted in this method. This method should return logs as a dictionary for *tournament* log file.
            - **on_tournament_end**: This callback is invoked after the tournament ends. **Tournament-based** logs, analysis and graph generation can be conducted in this method.
            - **dependencies**: The *logger* classes which must be called before this *logger*.
            - **get_path**: The directory path for logs & results.
            - **load_session_log**: Loads the session log of a tournament log row in *on_tournament_end*.
            - **save_session_data**: Saves any data of the session to use it in *on_tournament_end*.
            - **load_session_data**: Loads the saved data of a tournament log row in *on_tournament_end*.

        **Logs**: The session and tournament logs are *LogTable* objects. Each logger writes its columns into
        *namespaces* (e.g., *Session*, the name of an opponent model, or its own namespace) to avoid the conflicts
        between the column names.

        .. warning::
            If the sessions run in parallel (i.e., ``n_worker`` is not 1), the session callbacks are called in the
            worker processes, while ``on_tournament_end`` is called in the main process. Therefore, any variable
            assigned to ``self`` in a session callback is **not** available in ``on_tournament_end``. Use the logs,
            or ``save_session_data`` and ``load_session_data`` methods instead. Besides, the order of the rows in
            ``tournament_logs`` is the completion order of the sessions.
    """
    log_dir: str                                    #: The log directory
    log_format: LogFormat = DEFAULT_LOG_FORMAT      #: Format of the log files, set by the tournament

    def __init__(self, log_dir: str):
        """
            Constructor

            :param log_dir: The log directory
        """
        self.log_dir = log_dir

        self.initiate()

    def initiate(self):
        """
            This method is for initiating the logger before the tournament starts.

            :return: Nothing
        """

        pass

    def get_session_path(self, row: Dict[str, Any]) -> str:
        """
            This method provides the path of the session log file for the given tournament log row. The file name is
            taken from *FilePath* to support the repetitions (e.g., *_repeat2*). If the result directory is moved or
            copied, the session log in this result directory is preferred. For the old tournament logs without
            *FilePath*, the default file name in the log format is used.

            .. warning::
                Only for ``on_tournament_end`` with ``TournamentResults`` rows. Session callbacks should use
                ``session.session_log`` instead.

            :param row: Tournament log row
            :return: The path of the session log file
        """
        file_path = row.get("FilePath")

        if isinstance(file_path, str) and len(file_path) > 0:
            file_name = file_path.replace("\\", "/").split("/")[-1]  # For both Windows and POSIX paths
            local_path = self.get_path(os.path.join("sessions", file_name))

            if not os.path.isfile(local_path) and os.path.isfile(file_path):
                return file_path

            return local_path

        # Old tournament logs without FilePath
        domain_name = row["DomainName"]

        if isinstance(domain_name, float) and domain_name.is_integer():  # Excel may read the domain name as float
            domain_name = int(domain_name)

        return self.get_path(f"sessions/{row['AgentA']}_{row['AgentB']}_Domain{domain_name}"
                             f"{log_extension(self.log_format)}")

    def load_session_log(self, row: Dict[str, Any]) -> LogTable:
        """
            This method loads the session log of the given tournament log row in the log format.

            .. warning::
                Only for ``on_tournament_end`` with ``TournamentResults`` rows. Session callbacks should use
                ``session.session_log`` instead.

            :param row: Tournament log row
            :return: Session log
        """
        return LogTable.load(self.get_session_path(row), self.log_format)

    def get_session_data_path(self, session_path: str) -> str:
        """
            This method provides the path of the data file of this *logger* for the given session log file. The file
            path is generated automatically: *logger_data/<Logger class name>/<Session log file name>.pkl*

            :param session_path: Path of the session log file
            :return: The path of the data file
        """
        file_name = session_path.replace("\\", "/").split("/")[-1]  # For both Windows and POSIX paths

        return self.get_path(os.path.join("logger_data", type(self).__name__, file_name + ".pkl"))

    def save_session_data(self, session: Session, data: Any):
        """
            This method saves the given data of the session into a file via *pickle*, so it can be loaded in
            *on_tournament_end* even if the sessions run in parallel. The file path is generated automatically.

            :param session: Current negotiation session
            :param data: Any data which can be pickled
            :return: Nothing
        """
        data_path = self.get_session_data_path(session.log_path)

        os.makedirs(os.path.dirname(data_path), exist_ok=True)

        with open(data_path, "wb") as f:
            pickle.dump(data, f)

    def load_session_data(self, row: Dict[str, Any]) -> Any:
        """
            This method loads the data saved via *save_session_data* for the session of the given tournament log row.

            .. warning::
                Only for ``on_tournament_end`` with ``TournamentResults`` rows.

            :param row: Tournament log row
            :return: Saved data. None if no data is saved for the session.
        """
        data_path = self.get_session_data_path(self.get_session_path(row))

        if not os.path.isfile(data_path):
            return None

        with open(data_path, "rb") as f:
            return pickle.load(f)

    def before_session_start(self, session: Session) -> List[str]:
        """
            This method is for initiating the logger with the given negotiation session information.

            Also, this method provides the required namespaces

            :param session: Current negotiation session
            :return: List of namespaces
        """
        return []

    def on_offer(self, agent: str, offer: Bid, time: float, session: Session) -> LogRow:
        """
            This method will be called when an agent offers.

            :param agent: The agent who offered
            :param offer: The offered bid
            :param time: Current negotiation time
            :param session: Current negotiation session
            :return: LogRow to append into the session log file
        """
        return {}

    def on_accept(self, agent: str, offer: Bid, time: float, session: Session) -> LogRow:
        """
            This method will be called when an agent accepts an offer (i.e., *Accept* action), before the session log
            is saved.

            :param agent: The agent who accepted
            :param offer: The accepted bid
            :param time: Acceptance time
            :param session: Current negotiation session
            :return: LogRow to update the *Accept* row of the session log file
        """
        return {}

    def on_agreement(self, agent: str, offer: Bid, time: float, session: Session) -> LogRow:
        """
            This method will be called when an agent accepts an offer. The session log is already saved, and the agents
            are terminated.

            :param agent: The agent who accepted
            :param offer: The accepted bid
            :param time: Acceptance time
            :param session: Current negotiation session
            :return: LogRow to update the tournament log row of the session
        """
        return {}

    def on_failure(self, time: float, session: Session) -> LogRow:
        """
            This method will be called when the negotiation ends without any acceptance (i.e., *Failure*, *Error* or
            *TimedOut*). The session log is already saved, and the agents are terminated.

            :param time: End time
            :param session: Current negotiation session
            :return: LogRow to update the tournament log row of the session
        """
        return {}

    def on_session_end(self, final_row: LogRow, session: Session) -> LogRow:
        """
            This method will be called when the negotiation session ends.

            This method generate a log for tournament log file.

            :param final_row: The final log file. It includes the failure or acceptance logs.
            :param session: Current negotiation session
            :return: LogRow to append into the tournament log file
        """
        return {}

    def on_tournament_end(self, tournament_logs: LogTable, agent_names: List[str], domain_names: List[str], estimator_names: List[str]):
        """
            This method will be called when the tournament ends.

            .. warning::
                Use ``load_session_log(row)`` to read session files, and ``load_session_data(row)`` to read the data
                saved in the session callbacks. Do not use the variables assigned to ``self`` in the session
                callbacks, and do not rely on the order of the rows in ``tournament_logs``.

            :param tournament_logs: Whole tournament logs
            :param agent_names: List of agent name in the tournament
            :param domain_names: List of domain names in the tournament
            :param estimator_names: List of estimator name (i.e., opponent model) in the tournament
            :return: Nothing
        """
        pass

    @staticmethod
    def dependencies() -> FrozenSet[Type["AbstractLogger"]]:
        """
            This method provides the *logger* classes that this *logger* depends on. The tournament calls the callbacks
            of the dependencies before this *logger*, so their logs are available in the merged rows and
            *tournament_logs*. A subclass of a dependency also satisfies it.

            .. warning::
                Each dependency, or one of its subclasses, must be in the ``loggers`` list of the tournament
                configuration; otherwise, the tournament raises a ``ValueError``.

            :return: Set of logger classes. *Default empty set*.
        """
        return frozenset()

    def get_path(self, file_name: str) -> str:
        """
            This method generates the full path for given file name.

            :param file_name: File name in log directory
            :return: The full path
        """
        return os.path.join(self.log_dir, file_name)
