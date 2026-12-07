import ctypes
import threading
from typing import Optional


class KillableThread(threading.Thread):
    """
        This class is a subclass of built-in Thread class. It provides a kill function to terminate the thread.

        The thread is killed by raising *SystemExit* in it asynchronously (*PyThreadState_SetAsyncExc* of CPython), so
        the thread runs without any overhead until it is killed. As in any Python thread, the exception is raised when
        the thread returns from a native code (e.g., *time.sleep*).
    """
    __killed: bool              #: Killed flag
    __running: bool             #: Whether the target method is running, so there is something to kill
    __lock: threading.Lock      #: Lock to raise the exception only while the target method is running

    RESEND_INTERVAL: float = 0.05  #: Interval (in terms of seconds) to raise the exception again while it is alive

    def __init__(self, *args, **kwargs):
        """
            Constructor
        """
        threading.Thread.__init__(self, *args, **kwargs)
        self.__killed = False     # Set flag as false at the beginning
        self.__running = False
        self.__lock = threading.Lock()

    def start(self):
        """
            Override the run method in the Thread class to replace with our one.

            :return: Nothing
        """
        self.__killed = False
        self.__running = False
        self.__run_backup = self.run
        self.run = self.__run
        threading.Thread.start(self)

    def __run(self):
        """
            Call the target method, and ignore the *SystemExit* raised by *kill()*. The exception must not be raised
            before or after the target method, i.e., in the start or the clean-up of the thread.

            :return: Nothing
        """
        self.run = self.__run_backup

        try:
            with self.__lock:
                self.__running = True

            if not self.__killed:
                self.run()
        except SystemExit:
            if not self.__killed:
                raise
        finally:
            while True:
                try:
                    with self.__lock:
                        self.__running = False

                    # Clear the pending exception
                    ctypes.pythonapi.PyThreadState_SetAsyncExc(ctypes.c_ulong(self.ident), None)

                    break
                except SystemExit:  # The pending exception is raised
                    continue

    def __raise_exit(self):
        """
            Raise *SystemExit* in the thread asynchronously.

            :return: Nothing
        """
        with self.__lock:
            if self.__running:
                ctypes.pythonapi.PyThreadState_SetAsyncExc(ctypes.c_ulong(self.ident), ctypes.py_object(SystemExit))

    def kill(self):
        """
            This method terminates/kills the thread.

            Do not forget to call *join()* method after killing.

            :return: Nothing
        """
        self.__killed = True
        self.__raise_exit()

    def join(self, timeout: Optional[float] = None):
        """
            Wait until the thread terminates. If the thread is killed, the exception is raised again until the thread
            terminates, in case the thread catches it.

            :param timeout: Timeout in terms of seconds, *None* (default) for no timeout
            :return: Nothing
        """
        if not self.__killed:
            return threading.Thread.join(self, timeout)

        remaining = timeout

        while self.is_alive() and (remaining is None or remaining > 0):
            interval = self.RESEND_INTERVAL if remaining is None else min(self.RESEND_INTERVAL, remaining)

            threading.Thread.join(self, interval)

            if remaining is not None:
                remaining -= interval

            self.__raise_exit()

    @property
    def killed(self) -> bool:
        """
            This method returns the killed state

            :return: Whether the thread is killed, or not
        """

        return self.__killed
