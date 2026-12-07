import datetime
import inspect
import os
import random
import shutil
import time
import warnings
import zlib
from typing import Any, Callable, Dict, Iterator, Union, List, Tuple
import numpy as np
import pandas as pd
import domain_generator
from nenv.Agent import AgentClass
from nenv.logger import AbstractLogger, LoggerClass
from nenv.OpponentModel import OpponentModelClass
from nenv.PairingScheme import NegotiationCombination, PairingSchemeClass
from nenv.SessionManager import SessionManager
from nenv.utils import LogTable, LogRow, LogFormat, TournamentProcessMonitor, open_folder, log_extension
from nenv.utils.ProcessManager import WorkerPool
from nenv.utils.TournamentConfig import TournamentConfig


class Tournament:
    """
        This class conducts a tournament based on given settings.

        **Parallel sessions**:
            If *n_worker* is not 1, the sessions are run in parallel via worker processes. Each worker process has
            its own agents, opponent models and loggers, so the sessions cannot affect each other. Only this process
            writes the tournament log. Therefore, the order of the tournament rows is the completion order of the
            sessions.

            If a worker process is killed since an agent cannot be stopped (e.g., stuck in a native code), or it is
            terminated, the session is replayed from its journal. Thus, the loggers are called for that session, too.

        **Learning**:
            If *learning* is enabled (i.e., repeated negotiation), each agent gets the opponent name and its own
            storage directory (i.e., *agent_storage/<tournament name>/<agent name>/*) to keep its data between the
            sessions. The storage of the tournament is deleted when the tournament starts, except *continue* and
            *replay*. Note that the parallel workers run the sessions of an agent at the same time, so the order of
            the sessions is not guaranteed.
    """
    config: TournamentConfig                       #: Tournament configuration
    agent_classes: List[AgentClass]                #: List of Agent classes
    loggers: List[AbstractLogger]                  #: List of Logger classes
    domains: List[str]                             #: List of domains
    estimators: List[OpponentModelClass]           #: List of opponent models
    pairing_scheme: PairingSchemeClass             #: Pairing scheme which determines the negotiations
    deadline_time: Union[None, int, float]         #: Time-based deadline in terms of seconds
    deadline_round: Union[None, int]               #: Round-based deadline in terms of number of rounds
    result_dir: str                                #: The directory where the result logs will be extracted
    clean_result_dir: bool                         #: Whether the result directory is deleted before the tournament
    seed: Union[None, int]                         #: Random seed for whole tournament
    shuffle: bool                                  #: Whether the combinations will be shuffled, or not
    repeat: int                                    #: Number of repetition for each combination
    self_negotiation: bool                         #: Whether the agents negotiate with itself, or not
    continue_tournament: bool                      #: Whether the tournament continues from the existing results
    replay: bool                                   #: Whether the sessions are replayed from the existing session logs
    log_format: LogFormat                          #: File format of the session and tournament logs
    n_worker: int                                  #: Number of worker processes (resolved), 1 for no worker process
    previous_results: Dict[str, Dict[str, Any]]    #: Previous tournament rows of the session logs to replay
    tournament_process: TournamentProcessMonitor   #: Process monitor
    killed: bool                                   #: Whether the tournament process is killed, or not
    failure: Union[None, str]                      #: Error message if the tournament fails (set by the Web UI)
    storage_dir: Union[None, str]                  #: Storage directory of the agents, None without learning

    AGENT_STORAGE_DIR: str = "agent_storage"       #: Root directory of the agent storages of the tournaments

    def __init__(self, config: TournamentConfig):
        """
            Constructor

            :param config: Validated tournament configuration. See *TournamentConfig* for the settings.
        """
        self.config = config
        self.agent_classes = config.agents
        self.domains = config.domains
        self.estimators = config.estimators
        self.pairing_scheme = config.pairing_scheme
        self.deadline_time = config.deadline_time
        self.deadline_round = config.deadline_round
        self.log_format = config.log_format
        self.loggers = [logger_class(config.result_dir) for logger_class in self.__sort_loggers(config.loggers)]

        for logger in self.loggers:  # The loggers read the session logs in the same format
            logger.log_format = self.log_format

        self.result_dir = config.result_dir
        self.clean_result_dir = config.clean_result_dir
        self.seed = config.seed
        self.repeat = config.repeat
        self.self_negotiation = config.self_negotiation
        self.shuffle = config.shuffle
        self.continue_tournament = config.continue_tournament
        self.replay = config.replay
        self.n_worker = self._number_of_workers(config.n_worker)
        self.previous_results = {}
        self.tournament_process = TournamentProcessMonitor()
        self.killed = False
        self.failure = None
        self.storage_dir = os.path.join(self.AGENT_STORAGE_DIR, config.tournament_name) if config.learning else None

    def _prepare_output(self) -> bool:
        """
            This method sets the seed, prepares the result directory and the storage of the agents, generates the
            domains of the bundle and extracts the domain information into it. The existing results and the storage
            are kept if the tournament continues or replays.

            If the result directory is not empty and *clean_result_dir* is False, the user is asked via the console
            whether the files can be overwritten, even if the tournament is started via Web UI.

            :return: Whether the tournament can start
        """
        # Set seed
        if self.seed is not None:
            random.seed(self.seed)
            np.random.seed(self.seed)
            os.environ['PYTHONHASHSEED'] = str(self.seed)

        # Check the result directory
        keep_results = self._is_continuing() or self.replay

        if os.path.isdir(self.result_dir) and len(os.listdir(self.result_dir)) > 0:
            if keep_results:
                warnings.warn(f"Result directory ({self.result_dir}) is not empty, the existing results are used.")
            elif self.clean_result_dir:
                warnings.warn(f"Result directory ({self.result_dir}) is not empty, the existing files are deleted.")

                shutil.rmtree(self.result_dir)
            else:  # Ask the user
                answer = input(f"Result directory ({self.result_dir}) is not empty, the files may be overwritten. "
                               f"Do you want to continue? (Y/N): ")

                if answer.strip().lower() not in ["y", "yes"]:
                    print("Tournament is cancelled.")

                    return False

        # Clean the storage of the agents for a new tournament
        if self.storage_dir is not None:
            if not keep_results and os.path.isdir(self.storage_dir):
                shutil.rmtree(self.storage_dir)

            os.makedirs(self.storage_dir, exist_ok=True)

        # Create directories
        os.makedirs(os.path.join(self.result_dir, "sessions/"), exist_ok=True)

        # Generate the domains of the bundle, then extract the domain information into the result directory
        self.generate_domains(keep_results)
        self.extract_domains()

        return True

    def results_path(self, name: str = "results") -> str:
        """
            This method provides the path of the tournament log file in the log format.

            :param name: File name without extension, *default "results"*
            :return: File path (e.g., *results/results.parquet*)
        """
        return os.path.join(self.result_dir, name + log_extension(self.log_format))

    def session_file_name(self, agent_name_a: str, agent_name_b: str, domain_name: str, repeat_suffix: str) -> str:
        """
            This method provides the file name of the session log in the log format.

            :param agent_name_a: Name of AgentA
            :param agent_name_b: Name of AgentB
            :param domain_name: Domain name
            :param repeat_suffix: Suffix of the repetition (e.g., *_repeat2*)
            :return: File name (e.g., *AgentA_AgentB_Domain1.parquet*)
        """
        return "%s_%s_Domain%s%s%s" % (agent_name_a, agent_name_b, domain_name, repeat_suffix,
                                       log_extension(self.log_format))

    def _is_continuing(self) -> bool:
        """
            This method checks whether the tournament continues from the existing results.

            :return: Whether the tournament log exists in the result directory and the tournament continues
        """
        return self.continue_tournament and os.path.isfile(self.results_path())

    def run(self):
        """
            This method starts the tournament.

            :return: Nothing
        """
        if self.killed:  # Killed before it starts
            return

        continuing = self._is_continuing()

        if not self._prepare_output():
            return

        # Get all combinations
        negotiations = self.generate_combinations()

        # Names for logger
        agent_names = []
        estimator_names = []

        # Tournament log file
        tournament_logs = LogTable(["TournamentResults"])

        if self.replay:
            self.previous_results = self._previous_results()

            print("Replaying the tournament from the session logs.")

        if continuing:  # Skip the negotiations completed in the existing results
            tournament_logs = self._load_results()
            negotiations, agent_names, estimator_names = self._remaining_negotiations(negotiations, tournament_logs)

            print(f"Continuing the tournament: {len(tournament_logs)} negotiation(s) have already been completed.")

        tournament_logs.save(self.results_path(), self.log_format)

        self.tournament_process.initiate(len(negotiations))

        print(f'Started at {str(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"))}.')
        print("Total negotiation:", len(negotiations))

        if self.n_worker != 1:
            print(f"Number of Worker = {self.n_worker} / {os.cpu_count()}")

        if self.storage_dir is not None:
            print(f"Learning is enabled, the agents keep their data in: {self.storage_dir}")

            if self.n_worker != 1:
                warnings.warn("The parallel workers run the sessions of an agent at the same time, so the agents may "
                              "access their storage concurrently.")

        print("*" * 50)

        for session_result, session_agent_names, session_estimator_names in self.run_sessions(negotiations):
            tournament_logs.append(session_result)

            tournament_logs.save(self.results_path(), self.log_format)  # Save after each session

            # Get list of name for loggers
            estimator_names = session_estimator_names

            for agent_name in session_agent_names:
                if agent_name not in agent_names:
                    agent_names.append(agent_name)

            print(self.tournament_process.update(f"{session_agent_names[0]} vs. {session_agent_names[1]} in Domain: {session_result['TournamentResults']['DomainName']}", session_result["TournamentResults"]["SessionRealTime"]))

        if self.killed:  # Check for kill signal
            tournament_logs.save(self.results_path(), self.log_format)
            return

        self.tournament_process.end()
        print("*" * 50)
        print("Tournament has been done. Please wait for the analysis...")

        # Backup
        tournament_logs.save(self.results_path("results_backup"), self.log_format)

        # On tournament end
        for logger in self.loggers:
            logger.on_tournament_end(tournament_logs, agent_names, self.domains, estimator_names)

        # Save tournament logs
        tournament_logs.save(self.results_path(), self.log_format)

        print("Analysis has been completed.")
        print("*" * 50)

        print("Total Elapsed Time:", str(self.tournament_process.close()))

        # Show folder; this is a convenience, so a missing file manager (e.g., a headless server) is not a failure
        try:
            open_folder(self.result_dir)
        except OSError as error:
            print(f"Results are saved in: {self.result_dir} ({error})")

    def run_sessions(self, negotiations: List[Tuple[AgentClass, AgentClass, str, str]]) -> \
            Iterator[Tuple[LogRow, List[str], List[str]]]:
        """
            This method runs the negotiation sessions until the tournament is killed. The sessions are run one by one
            in this process if *n_worker* is 1. Otherwise, they are run in parallel via the worker processes, and
            provided as they are completed.

            :param negotiations: List of (AgentA class, AgentB class, domain name, repeat suffix)
            :return: Tournament row, agent names and estimator names of each completed session
        """
        if self.n_worker == 1:
            for negotiation in negotiations:
                if self.killed:
                    return

                yield self.run_session(*negotiation)

            return

        pool = WorkerPool(self.n_worker, Tournament.create_worker, (self.config, self.previous_results),
                          os.path.join(self.result_dir, "temp/"))

        try:
            for negotiation, session_result, failure in pool.run(negotiations, lambda: self.killed):
                if failure is None:
                    yield session_result
                else:  # The worker process is killed
                    pool.submit(self._recover_session(negotiation, *failure))
        finally:
            shutil.rmtree(os.path.join(self.result_dir, "temp/"), ignore_errors=True)  # Journals

    def run_session(self, agent_class_1: AgentClass, agent_class_2: AgentClass, domain_name: str, repeat_suffix: str,
                    recovered_result: Union[None, Dict[str, Any]] = None) -> Tuple[LogRow, List[str], List[str]]:
        """
            This method runs a negotiation session. It is called in a worker process if *n_worker* is not 1.

            :param agent_class_1: Class of AgentA
            :param agent_class_2: Class of AgentB
            :param domain_name: Domain name
            :param repeat_suffix: Suffix of the repetition (e.g., *_repeat2*)
            :param recovered_result: Tournament row of the session recovered from a killed worker process to replay
                it. *Default None*
            :return: Tournament row, agent names and estimator names of the session
        """
        if self.seed is not None:  # Each session has its own seed, so the order of the sessions does not matter
            session_name = "%s_%s_%s%s" % (agent_class_1.__name__, agent_class_2.__name__, domain_name, repeat_suffix)
            session_seed = (self.seed + zlib.crc32(session_name.encode())) % (2 ** 32)

            random.seed(session_seed)
            np.random.seed(session_seed)

        # Start session
        session_runner = SessionManager(agent_class_1, agent_class_2, domain_name, self.deadline_time, self.deadline_round, list(self.estimators), self.loggers, self.storage_dir)

        session_path = self.session_file_name(session_runner.agentA.name, session_runner.agentB.name, domain_name,
                                              repeat_suffix)

        session_log_path = os.path.join(self.result_dir, "sessions/", session_path)
        replay = (self.replay or recovered_result is not None) and os.path.isfile(session_log_path)
        previous_result = self.previous_results.get(session_path) if recovered_result is None else recovered_result

        if self.replay and not replay:
            warnings.warn(f"Session log ({session_path}) cannot be found, the session is run normally.")

        session_start_time = time.time()
        session_result = session_runner.run(session_log_path, replay, previous_result, self.log_format)
        session_end_time = time.time()

        # Update total elapsed time
        session_elapsed_time = session_end_time - session_start_time

        if replay and previous_result is not None and "SessionRealTime" in previous_result:  # Keep the real one
            session_elapsed_time = previous_result["SessionRealTime"]

        session_result["TournamentResults"]["SessionRealTime"] = session_elapsed_time

        return session_result, [session_runner.agentA.name, session_runner.agentB.name], \
            [estimator.name for estimator in session_runner.agentA.estimators]

    def _recover_session(self, negotiation: tuple, result: str, agent_no: str, session_rows: List[Dict[str, Any]],
                         session_elapsed_time: float) -> tuple:
        """
            This method recovers the session of a killed worker process. The session log is written from the journal
            of the worker process, so the session can be replayed in another worker process to call the loggers.

            :param negotiation: Negotiation of the killed worker process
            :param result: *"TimedOut"* if the worker process is killed by the watchdog, *"Error"* if it is terminated
            :param agent_no: The agent which was running, *'A'* or *'B'*. *'-'* if no agent was running.
            :param session_rows: *Session* rows in the journal
            :param session_elapsed_time: Elapsed time of the session in terms of seconds
            :return: Negotiation with the recovered tournament row to replay
        """
        agent_class_1, agent_class_2, domain_name, repeat_suffix = negotiation[:4]

        session_runner = SessionManager(agent_class_1, agent_class_2, domain_name, self.deadline_time, self.deadline_round, [], [])

        session_path = self.session_file_name(session_runner.agentA.name, session_runner.agentB.name, domain_name,
                                              repeat_suffix)

        session_log_path = os.path.join(self.result_dir, "sessions/", session_path)

        if len(negotiation) > 4 or (self.replay and os.path.isfile(session_log_path)):  # It was already a replay
            raise RuntimeError(f"Worker process is terminated while replaying the session log ({session_path}).")

        warnings.warn(f"Worker process is killed ({result}), the session ({session_path}) is replayed.")

        session_log = LogTable(["Session"])

        for row in session_rows:
            session_log.append({"Session": row})

        session_log.save(session_log_path, self.log_format)

        recovered_result = {
            "Result": result,
            "Who": agent_no,
            "Time": session_rows[-1]["Time"] if len(session_rows) > 0 else 0.,
            "SessionRealTime": session_elapsed_time
        }

        return agent_class_1, agent_class_2, domain_name, repeat_suffix, recovered_result

    @staticmethod
    def create_worker(config: TournamentConfig, previous_results: Dict[str, Dict[str, Any]]) -> Callable:
        """
            This method is called in a worker process to create its own tournament which runs the sessions.

            :param config: Tournament configuration
            :param previous_results: Previous tournament rows of the session logs to replay
            :return: Method to run a session
        """
        tournament = Tournament(config)
        tournament.previous_results = previous_results

        return tournament.run_session

    def _load_results(self) -> LogTable:
        """
            This method loads the existing tournament log. The domain names are kept as text (e.g., *"01"*).

            :return: Tournament log
        """
        return LogTable.load(self.results_path(), self.log_format, dtype={"TournamentResults": {"DomainName": str}})

    def _remaining_negotiations(self, negotiations: List[Tuple[AgentClass, AgentClass, str, str]],
                                tournament_logs: LogTable) -> Tuple[List[Tuple[AgentClass, AgentClass, str, str]],
                                                                    List[str], List[str]]:
        """
            This method removes the negotiations completed in the existing results.

            :param negotiations: All negotiations of the tournament
            :param tournament_logs: Loaded tournament log
            :return: Remaining negotiations, agent names and estimator names
        """
        completed = set()

        if "TournamentResults" in tournament_logs and len(tournament_logs) > 0:
            completed = {self._file_name(path) for path in tournament_logs.to_data_frame("TournamentResults")["FilePath"]}

        remaining, agent_names, estimator_names, names = [], [], [], {}

        for agent_class_1, agent_class_2, domain_name, repeat_suffix in negotiations:
            if (agent_class_1, agent_class_2, domain_name) not in names:  # Agent names are known after creation
                session_runner = SessionManager(agent_class_1, agent_class_2, domain_name, self.deadline_time,
                                                self.deadline_round, list(self.estimators), [])

                names[(agent_class_1, agent_class_2, domain_name)] = (session_runner.agentA.name,
                                                                      session_runner.agentB.name)
                estimator_names = [estimator.name for estimator in session_runner.agentA.estimators]

            agent_name_1, agent_name_2 = names[(agent_class_1, agent_class_2, domain_name)]

            for agent_name in [agent_name_1, agent_name_2]:
                if agent_name not in agent_names:
                    agent_names.append(agent_name)

            if self.session_file_name(agent_name_1, agent_name_2, domain_name, repeat_suffix) not in completed:
                remaining.append((agent_class_1, agent_class_2, domain_name, repeat_suffix))

        return remaining, agent_names, estimator_names

    def _previous_results(self) -> Dict[str, Dict[str, Any]]:
        """
            This method reads the previous tournament rows from the tournament log for the replay.

            :return: Previous tournament rows for each session log file name
        """
        if not os.path.isfile(self.results_path()):
            return {}

        results = self._load_results()

        if "TournamentResults" not in results or len(results) == 0:
            return {}

        return {self._file_name(row["FilePath"]): row
                for row in results.to_data_frame("TournamentResults").to_dict("records")}

    @staticmethod
    def _file_name(path: Any) -> str:
        """
            This method provides the file name of the given Windows or POSIX path.

            :param path: File path
            :return: File name
        """
        return str(path).replace("\\", "/").split("/")[-1]

    @staticmethod
    def _number_of_workers(n_worker: int) -> int:
        """
            This method provides the number of worker processes. A negative *n_worker* counts from all threads of the
            machine: -1 uses all threads, -2 leaves one thread idle, and so on. At least one worker is used.

            :param n_worker: Number of worker processes in the configuration
            :return: Number of worker processes
        """
        if n_worker > 0:
            return n_worker

        n_thread = os.cpu_count() or 1

        if n_thread + 1 + n_worker < 1:
            warnings.warn(f"n_worker = {n_worker} leaves more threads idle than the machine has ({n_thread}); at "
                          f"most {n_thread - 1} threads can be left idle (n_worker = {-n_thread}). One worker is "
                          f"used.")

        return max(1, n_thread + 1 + n_worker)

    def generate_combinations(self) -> List[NegotiationCombination]:
        """
            This method generates all combinations of negotiations via the pairing scheme. Each combination also
            includes the suffix of the session log file name to separate the repetitions (e.g., *_repeat2*).

            :return: List of (AgentA class, AgentB class, domain name, repeat suffix)
        """
        return self.pairing_scheme()(self.config)

    def generate_domains(self, keep_results: bool):
        """
            This method generates the domains of the bundle as the domains of the tournament. If the existing results
            are kept (i.e., *continue* or *replay*), the domains of the previous run (i.e., *domains.xlsx* in the
            result directory) are used instead of generating again, so the same domains are negotiated. The
            configuration is updated without the bundle, so the pairing scheme and the worker processes use the
            generated domains.

            :param keep_results: Whether the existing results are kept
            :return: Nothing
        """
        bundle = self.config.bundle

        if bundle is None:
            return

        previous_path = os.path.join(self.result_dir, "domains.xlsx")

        if keep_results and os.path.isfile(previous_path):
            domains = list(pd.read_excel(previous_path, sheet_name="domains", dtype={"DomainName": str})["DomainName"])

            print(f"The bundle is not generated again, the {len(domains)} domains of the previous run are used.")
        else:
            print("Generating the domain bundle...")

            rows, failed = domain_generator.generate_domain_bundle(bundle)
            domains = [row["DomainName"] for row in rows]

            if len(failed) > 0:
                warnings.warn(f"{len(failed)} domains of the bundle cannot be generated: {', '.join(failed)}")

        if len(domains) == 0:
            raise ValueError("No domain of the bundle can be generated.")

        self.domains = domains
        self.config = self.config.model_copy(update={"domains": self.domains, "bundle": None})

    def extract_domains(self):
        """
            This method extracts the domain information into the result directory.

            :return: Nothing
        """
        # DomainName is read as string to keep the leading zeros (e.g., "01")
        full_domains = pd.read_excel("domains/catalog.xlsx", sheet_name="domains", dtype={"DomainName": str})

        domains = full_domains[full_domains["DomainName"].isin(self.domains)]
        domains = domains.loc[:, ~domains.columns.str.startswith("Unnamed")]  # Remove the index column

        domains.to_excel(os.path.join(self.result_dir, "domains.xlsx"), sheet_name="domains", index=False)

    @staticmethod
    def __sort_loggers(logger_classes: List[LoggerClass]) -> List[LoggerClass]:
        """
            This method sorts the logger classes based on their dependencies. Each logger is placed after the loggers
            which are its dependencies or their subclasses, so its callbacks can use their logs. Otherwise, the given
            order is kept.

            :param logger_classes: Ordered list of logger classes (i.e., subclass of AbstractLogger class)
            :return: Sorted list of logger classes
        """
        # Find the required loggers in the given list for each logger
        requirements = {}
        missing = set()

        for logger_class in logger_classes:
            requirements[logger_class] = set()

            for dependency in logger_class.dependencies():
                if not inspect.isclass(dependency) or not issubclass(dependency, AbstractLogger):
                    raise TypeError(f"Dependencies of {logger_class.__name__} must be AbstractLogger subclasses.")

                providers = [other for other in logger_classes if other is not logger_class and issubclass(other, dependency)]

                if len(providers) == 0:
                    missing.add(dependency.__name__)

                requirements[logger_class].update(providers)

        if len(missing) > 0:
            raise ValueError(f"Missing dependencies in loggers: {sorted(missing)}")

        # Place the loggers whose requirements are already placed
        sorted_classes = []
        remaining = list(logger_classes)

        while len(remaining) > 0:
            ready = [logger_class for logger_class in remaining if requirements[logger_class].issubset(sorted_classes)]

            if len(ready) == 0:
                raise ValueError(f"Circular dependencies in loggers: {[logger_class.__name__ for logger_class in remaining]}")

            sorted_classes.extend(ready)
            remaining = [logger_class for logger_class in remaining if logger_class not in ready]

        return sorted_classes
