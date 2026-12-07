import multiprocessing
import os
import pickle
import time
import traceback
import warnings
from multiprocessing.connection import Connection, wait
from typing import Callable, Dict, Iterator, List, Tuple, Union, Any
from nenv.utils.KillableThread import KillableThread


class Watchdog:
    """
        This class is shared between a worker process and *WorkerPool*. The worker process announces the running
        process (e.g., the call of an agent) with its time limit, and writes the session rows into a journal file.
        Thus, the pool can kill the worker process when the process cannot be killed in it (e.g., stuck in a native
        code), and the session can be replayed from the journal.
    """
    TOLERANCE: float = 3.       #: Tolerance (sec) for the worker process to kill the timed-out process itself

    limit: Any                  #: Shared time when the running process must end, 0 if no process is running
    name: Any                   #: Shared name of the running process (e.g., *'A'*), *'-'* if no process is running
    journal_path: str           #: Journal file path of the worker process

    def __init__(self, journal_path: str):
        """
            Constructor

            :param journal_path: Journal file path of the worker process
        """
        context = multiprocessing.get_context("spawn")

        self.limit = context.Value('d', 0., lock=False)
        self.name = context.Value('c', b'-', lock=False)
        self.journal_path = journal_path

    def start(self, name: str, timeout: float):
        """
            This method is called in the worker process before a process starts.

            :param name: Name of the process as a single character (e.g., *'A'* or *'B'* for the agents)
            :param timeout: Timeout of the process in terms of seconds
            :return: Nothing
        """
        self.name.value = name.encode()
        self.limit.value = time.time() + timeout + self.TOLERANCE

    def expire(self):
        """
            This method is called in the worker process when the timed-out process cannot be killed. The pool kills the
            worker process without waiting for the tolerance.

            :return: Nothing
        """
        self.limit.value = time.time()

    def stop(self):
        """
            This method is called in the worker process after the process ends.

            :return: Nothing
        """
        self.limit.value = 0.
        self.name.value = b'-'

    def is_timed_out(self) -> bool:
        """
            This method is called in the pool to check the running process of the worker process.

            :return: Whether the running process exceeds its time limit with the tolerance
        """
        return 0. < self.limit.value < time.time()

    def log(self, row: Dict[str, Any]):
        """
            This method is called in the worker process to write a row into the journal.

            :param row: Row (e.g., *Session* row of an offer)
            :return: Nothing
        """
        with open(self.journal_path, "ab") as f:
            pickle.dump(row, f)

    def clear(self):
        """
            This method is called in the worker process to clear the journal before a job starts.

            :return: Nothing
        """
        open(self.journal_path, "wb").close()

    def read(self) -> List[Dict[str, Any]]:
        """
            This method is called in the pool to read the journal of the killed worker process.

            :return: Rows in the journal
        """
        rows = []

        if not os.path.isfile(self.journal_path):
            return rows

        with open(self.journal_path, "rb") as f:
            while True:
                try:
                    rows.append(pickle.load(f))
                except (EOFError, pickle.UnpicklingError):  # End of the journal, or a partially written row
                    break

        return rows


class ProcessManager:
    """
        This class helps us to set time-out for a process.
    """
    KILL_TIMEOUT: float = 1.    #: Time (sec) for the killed thread to terminate

    watchdog: Union[None, Watchdog] = None  #: Watchdog if this is a worker process of *WorkerPool*, otherwise None

    return_val: Any             #: Return value of the process
    timeout: float              #: Timeout in terms of seconds
    timed_out: bool             #: The process is timed-out or not
    exception: Exception        #: Exception if it occurs
    has_exception: bool         #: If any exception is occurred, or not
    process: Callable           #: Process will be called
    thread: KillableThread      #: Thread object

    def __init__(self):
        """
            Constructor
        """

        # Default values
        self.return_val = None
        self.timeout = 0.
        self.time_outed = False
        self.process = lambda args: {}
        self.exception = None
        self.has_exception = False

    def _run(self, args: Union[list, dict, None], return_dict: dict):
        """
            This method is a wrapper to run the process with given arguments. It also handles the exception if it
            occurs.

            :param args: Given arguments as a list, dictionary or none
            :param return_dict: Return dictionary
            :return: None
        """

        try:
            # Handle different kinds of arguments.
            if not args:
                return_dict["return_val"] = self.process()
            elif isinstance(args, list):
                return_dict["return_val"] = self.process(*args)
            else:
                return_dict["return_val"] = self.process(**args)
        except Exception as e:  # Keep the exception
            return_dict["exception"] = e
            return_dict["has_exception"] = True

    def run(self, process: Callable, timeout: float, args: Union[list, dict, None] = None, name: str = '-') -> object:
        """
            This method calls the process with given arguments by setting a timeout. It returns the output of the
            process. If the process is killed due to the timeout, timed_out variable becomes true.

            It also handles any exception occurred. The occurred exception is also kept in this object.

            **Note**: The thread cannot be killed while it runs a native code. If it does not terminate in
            *KILL_TIMEOUT*, the pool kills the worker process immediately in a worker process of *WorkerPool*.
            Otherwise, the thread is abandoned: it terminates when the native code returns.

            :param process: The process will be called
            :param timeout: Timeout in terms of seconds
            :param args: Given arguments as a list, dictionary or none
            :param name: Name of the process as a single character for the watchdog (e.g., *'A'* or *'B'*)
            :return: Return value of the process
        """
        # Initial values
        self.return_val = None
        self.timeout = timeout
        self.process = process
        self.time_outed = False
        self.has_exception = False

        # Return dictionary of the process
        return_dict = {}
        return_dict["return_val"] = None
        return_dict["exception"] = None
        return_dict["has_exception"] = False

        # Start the process with a timeout
        self.thread = KillableThread(target=self._run, args=(args, return_dict))
        self.thread.daemon = True

        if ProcessManager.watchdog is not None:  # Worker process
            ProcessManager.watchdog.start(name, timeout)

        self.thread.start()

        self.thread.join(timeout=self.timeout)

        # If timed-out
        if self.thread.is_alive():
            self.time_outed = True
            self.thread.kill()
            self.thread.join(timeout=self.KILL_TIMEOUT)

            if self.thread.is_alive():  # It cannot be killed (e.g., stuck in a native code)
                if ProcessManager.watchdog is not None:  # The pool kills this worker process
                    ProcessManager.watchdog.expire()
                    self.thread.join()
                else:
                    warnings.warn("The timed-out process cannot be killed, it is abandoned.")

        if ProcessManager.watchdog is not None:  # Worker process
            ProcessManager.watchdog.stop()

        if self.time_outed:  # The result of the killed process is ignored
            self.exception = None

            return None

        # Get variables from the return dictionary
        self.return_val = return_dict["return_val"]
        self.exception = return_dict["exception"]
        self.has_exception = return_dict["has_exception"]

        return self.return_val  # Return value of the given process


class Worker:
    """
        This class holds a worker process of *WorkerPool*.
    """
    process: multiprocessing.Process    #: Worker process
    connection: Connection              #: Connection to send the jobs and receive the results
    watchdog: Watchdog                  #: Watchdog shared with the worker process
    job: Any                            #: Running job, None if the worker is idle
    start_time: float                   #: Start time of the running job

    def __init__(self, factory: Callable, args: tuple, journal_path: str):
        """
            Constructor

            :param factory: Method which creates the process of the worker (i.e., a callable to run the jobs)
            :param args: Arguments of the factory
            :param journal_path: Journal file path of the worker process
        """
        context = multiprocessing.get_context("spawn")  # Same behavior for each operating system

        self.connection, worker_connection = context.Pipe()
        self.watchdog = Watchdog(journal_path)
        self.job = None
        self.start_time = 0.

        self.process = context.Process(target=run_worker, args=(worker_connection, self.watchdog, factory, args),
                                       daemon=True)
        self.process.start()

        worker_connection.close()  # Only the worker process keeps it, so its termination can be detected

    def kill(self):
        """
            This method kills the worker process.

            :return: Nothing
        """
        self.process.kill()
        self.process.join()
        self.connection.close()


class WorkerPool:
    """
        This class runs the jobs in parallel via worker processes. Each worker process has its own memory, so the jobs
        cannot affect each other. A worker process creates its process (i.e., a callable) via the given factory once.
        Then, it runs the given jobs one by one.

        **Watchdog**:
            The pool kills a worker process if its running process (e.g., the call of an agent) cannot be killed in
            the worker process after the timeout. The pool also detects a terminated worker process (e.g., crashed).
            In both cases, the job is provided with a failure, and a new worker process is started.
    """
    n_worker: int               #: Number of worker processes
    factory: Callable           #: Method which creates the process of a worker
    args: tuple                 #: Arguments of the factory
    journal_dir: str            #: Directory of the journal files
    workers: List[Worker]       #: Worker processes
    jobs: List[tuple]           #: Waiting jobs

    def __init__(self, n_worker: int, factory: Callable, args: tuple, journal_dir: str):
        """
            Constructor

            :param n_worker: Number of worker processes
            :param factory: Method which creates the process of a worker (i.e., a callable to run the jobs). It must
                be importable in the worker processes.
            :param args: Arguments of the factory
            :param journal_dir: Directory of the journal files
        """
        self.n_worker = n_worker
        self.factory = factory
        self.args = args
        self.journal_dir = journal_dir
        self.workers = []
        self.jobs = []

    def submit(self, job: tuple):
        """
            This method adds a new job while the pool is running.

            :param job: Arguments of the process
            :return: Nothing
        """
        self.jobs.append(job)

    def run(self, jobs: List[tuple], is_killed: Callable[[], bool]) -> Iterator[Tuple[tuple, Any, Union[None, tuple]]]:
        """
            This method runs the jobs and provides them as they are completed, so the order is not kept.

            **Failure**: If the worker process of a job is killed by the watchdog or terminated, the failure is
            provided as (*"TimedOut"* or *"Error"*, name of the running process, rows in the journal, elapsed time)
            instead of the result.

            :param jobs: List of jobs. Each job is the arguments of the process.
            :param is_killed: Method which tells whether the pool must stop. The worker processes are killed.
            :return: Job, result of the job and failure. The failure is None if the job is completed.
        """
        os.makedirs(self.journal_dir, exist_ok=True)

        self.jobs = list(jobs)
        self.workers = [Worker(self.factory, self.args, os.path.join(self.journal_dir, "worker%d.journal" % i))
                        for i in range(min(self.n_worker, len(self.jobs)))]

        try:
            while len(self.jobs) > 0 or any(worker.job is not None for worker in self.workers):
                if is_killed():
                    return

                # Give the waiting jobs to the idle workers
                for worker in self.workers:
                    if worker.job is None and len(self.jobs) > 0:
                        worker.job = self.jobs.pop(0)
                        worker.start_time = time.time()

                        worker.connection.send(worker.job)

                ready = wait([worker.connection for worker in self.workers if worker.job is not None], timeout=0.1)

                for i, worker in enumerate(self.workers):
                    job = worker.job

                    if job is None:
                        continue

                    if worker.connection in ready:
                        try:
                            succeeded, result = worker.connection.recv()
                        except (EOFError, OSError):  # The worker process is terminated
                            yield job, None, self.__restart(i, "Error")

                            continue

                        worker.job = None

                        if not succeeded:  # Exception in the job
                            raise RuntimeError(result)

                        yield job, result, None
                    elif worker.watchdog.is_timed_out():  # The process cannot be killed in the worker process
                        yield job, None, self.__restart(i, "TimedOut")
        finally:
            for worker in self.workers:
                worker.kill()

            self.workers = []

    def __restart(self, i: int, result: str) -> Tuple[str, str, List[Dict[str, Any]], float]:
        """
            This method kills the worker process and starts a new one.

            :param i: Index of the worker
            :param result: *"TimedOut"* if the worker process is killed by the watchdog, *"Error"* if it is terminated
            :return: Failure of the running job
        """
        worker = self.workers[i]

        name = worker.watchdog.name.value.decode()
        elapsed_time = time.time() - worker.start_time

        worker.kill()

        rows = worker.watchdog.read()

        self.workers[i] = Worker(self.factory, self.args, worker.watchdog.journal_path)

        return result, name, rows, elapsed_time


def run_worker(connection: Connection, watchdog: Watchdog, factory: Callable, args: tuple):
    """
        This method is the main method of a worker process of *WorkerPool*. It creates its process via the factory,
        and runs the received jobs until the pool kills it.

        :param connection: Connection to receive the jobs and send the results
        :param watchdog: Watchdog shared with the pool
        :param factory: Method which creates the process (i.e., a callable to run the jobs)
        :param args: Arguments of the factory
        :return: Nothing
    """
    ProcessManager.watchdog = watchdog

    try:
        process = factory(*args)

        while True:
            job = connection.recv()

            watchdog.clear()

            try:
                result = (True, process(*job))
            except Exception:  # The pool raises it
                result = (False, traceback.format_exc())

            connection.send(result)
    except (EOFError, KeyboardInterrupt):  # The pool is closed
        pass
