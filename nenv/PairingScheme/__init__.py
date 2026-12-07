"""
    This module contains the pairing schemes which determine the negotiations of a tournament.
"""

import typing

from nenv.PairingScheme.AbstractPairingScheme import AbstractPairingScheme, NegotiationCombination

PairingSchemeClass = typing.TypeVar('PairingSchemeClass', bound=AbstractPairingScheme.__class__)
"""
    Type variable of AbstractPairingScheme class to declare a type for a variable
"""

from nenv.PairingScheme.RoundRobin import RoundRobin
from nenv.PairingScheme.OneVsAll import OneVsAll


__all__ = [
    "AbstractPairingScheme", "PairingSchemeClass", "NegotiationCombination", "RoundRobin", "OneVsAll",
]
