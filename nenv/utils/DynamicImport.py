import importlib
import inspect
from nenv.Agent import AgentClass, AbstractAgent
from nenv.OpponentModel import OpponentModelClass, AbstractOpponentModel
from nenv.logger import LoggerClass, AbstractLogger
from nenv.PairingScheme import PairingSchemeClass, AbstractPairingScheme


def load_class(class_path: str, default_module: str, base_class: type) -> type:
    """
        This method loads a class in runtime.

        Note that class must be a subclass of the given base class.

        :param class_path: Path to class, or only the class name if it is in the default module
        :param default_module: The module of the class when only the class name is given
        :param base_class: The base class
        :return: The loaded class
    """
    class_path = class_path.strip()

    if "." in class_path:
        modules = class_path.split(".")

        path = ".".join(modules[:-1])
        class_name = modules[-1]
    else:
        path = default_module
        class_name = class_path

    loaded_class = getattr(importlib.import_module(path), class_name)

    if not inspect.isclass(loaded_class) or not issubclass(loaded_class, base_class):
        raise TypeError(f"{path}.{class_name} is not a subclass of {base_class.__name__} class.")

    return loaded_class


def load_agent_class(class_path: str) -> AgentClass:
    """
        This method loads agent in runtime.

        Note that class must be a subclass of **AbstractAgent**

        :param class_path: Path to agent
        :return: The class of the agent
    """
    return load_class(class_path, "agents", AbstractAgent)


def load_estimator_class(class_path: str) -> OpponentModelClass:
    """
        This method loads opponent model in runtime.

        Note that class must be a subclass of **AbstractOpponentModel**

        :param class_path: Path to opponent model
        :return: The class of the opponent model
    """
    return load_class(class_path, "opponent_models", AbstractOpponentModel)


def load_logger_class(class_path: str) -> LoggerClass:
    """
        This method loads logger in runtime.

        Note that class must be a subclass of **AbstractLogger**

        :param class_path: Path to logger
        :return: The class of the logger
    """
    return load_class(class_path, "nenv.logger", AbstractLogger)


def load_pairing_scheme_class(class_path: str) -> PairingSchemeClass:
    """
        This method loads pairing scheme in runtime.

        Note that class must be a subclass of **AbstractPairingScheme**

        :param class_path: Path to pairing scheme
        :return: The class of the pairing scheme
    """
    return load_class(class_path, "nenv.PairingScheme", AbstractPairingScheme)
