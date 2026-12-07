"""
    Reservation floor for the agents whose original strategies do not consider the reservation value.
"""

import functools
from typing import Callable

from nenv.Action import Action, Accept
from nenv.Agent import AbstractAgent


def reservation_floor(act: Callable[[AbstractAgent, float], Action]) \
        -> Callable[[AbstractAgent, float], Action]:
    """
        This decorator wraps the *act* method of an agent. When the agent offers a bid below its reservation value, the
        reservation bid itself is offered instead (via *AbstractAgent.make_offer*). Acceptances and the internal state
        of the agent are not changed.

        Use it for an existing strategy with many return paths (e.g., a re-implemented ANAC agent); in a new agent,
        return *self.make_offer(bid)* in *act* instead.

        :param act: The *act* method of the agent
        :return: The *act* method with the reservation floor
    """

    @functools.wraps(act)
    def wrapper(self: AbstractAgent, t: float) -> Action:
        action = act(self, t)

        if isinstance(action, Accept):
            return action

        return self.make_offer(action.bid)

    return wrapper
