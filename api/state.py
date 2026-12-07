import threading
from contextlib import contextmanager
from typing import Dict, Set, Union

from flask import current_app

import nenv


class ServerState:
    """
        **Server state**:
            The shared state of the Web server: the tournaments started from the Web UI, the running tournament, the
            running domain operations and the unsaved bid space previews. A tournament and the domain operations
            cannot run together, since the tournament reads the domains that the domain operations change.
    """
    lock: threading.RLock                       #: Lock of the state
    tournaments: Dict[str, nenv.Tournament]     #: Configuration path -> tournament started from the Web UI
    running: Set[str]                           #: Configuration paths of the running tournaments
    domain_jobs: int                            #: Number of running domain operations
    previews: Dict[str, bytes]                  #: Domain name -> unsaved bid space image (JPEG)

    def __init__(self):
        """
            Constructor
        """
        self.lock = threading.RLock()
        self.tournaments = {}
        self.running = set()
        self.domain_jobs = 0
        self.previews = {}

    def require_idle(self):
        """
            This method checks that no tournament and no domain operation is running.

            :return: Nothing
        """
        if self.running:
            raise ValueError("Wait for the active tournament to finish before changing domains or starting another "
                             "run.")

        if self.domain_jobs:
            raise ValueError("Wait for the running domain operation to finish before starting a tournament.")

    @contextmanager
    def domain_operation(self):
        """
            This method reserves the domains for an operation. The lock is not held during the slow generation.

            :return: Nothing
        """
        with self.lock:
            if self.running:
                raise ValueError("Wait for the active tournament to finish before changing domains or starting "
                                 "another run.")

            self.domain_jobs += 1

        try:
            yield
        finally:
            with self.lock:
                self.domain_jobs -= 1

    def set_preview(self, name: str, image: Union[None, bytes]):
        """
            This method stores the unsaved bid space image of a domain, or drops it.

            :param name: Domain name
            :param image: JPEG image, or None to drop the preview
            :return: Nothing
        """
        with self.lock:
            if image is None:
                self.previews.pop(name, None)
            else:
                self.previews[name] = image

    def preview(self, name: str) -> Union[None, bytes]:
        """
            This method provides the unsaved bid space image of a domain.

            :param name: Domain name
            :return: JPEG image, or None when there is no preview
        """
        with self.lock:
            return self.previews.get(name)


def get_state() -> ServerState:
    """
        This method provides the state of the current application.

        :return: Server state
    """
    return current_app.extensions["negolog"]
