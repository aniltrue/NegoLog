import glob
import importlib
import inspect
import re
from typing import Dict

from flask import Blueprint, current_app

import nenv
import nenv.logger
import opponent_models
from nenv import AbstractAgent
from nenv.logger import AbstractLogger
from nenv.OpponentModel import AbstractOpponentModel
from nenv.PairingScheme import AbstractPairingScheme
from nenv.utils.DynamicImport import load_agent_class, load_estimator_class, load_logger_class, \
    load_pairing_scheme_class
from nenv.utils.TournamentConfig import TournamentConfig
from api.responses import parse_body, respond
from api.schemas.components import AgentCatalog, CheckedComponent, CheckedLogger, CheckedPairingScheme, \
    ComponentInfo, ComponentPath, LoggerCatalog, LoggerInfo, OpponentModelCatalog, PairingSchemeCatalog

blueprint = Blueprint("components", __name__, url_prefix="/api")


def description(component_class: type) -> str:
    """
        This method provides the first paragraph of the docstring of a class, which is the tooltip of the component in
        the web interface. A paragraph with only a bold title (e.g., "**MyAgent by Name**:") is joined with the next
        paragraph. Sphinx fields and directives (e.g., ":param", "..") are not descriptions.

        :param component_class: Class
        :return: Description in a single line, empty if the class has no docstring
    """
    # Only the own docstring of the class: an inherited one (e.g., of AbstractAgent) does not describe it
    docstring = inspect.cleandoc(component_class.__dict__.get("__doc__") or "")
    paragraphs = [" ".join(paragraph.split()) for paragraph in docstring.split("\n\n") if paragraph.strip()]

    if len(paragraphs) == 0 or paragraphs[0].startswith((":", "..")):
        return ""

    if re.fullmatch(r"\*\*[^*]+\*\*:?", paragraphs[0]) and len(paragraphs) > 1 \
            and not paragraphs[1].startswith((":", "..")):
        return paragraphs[0] + " " + paragraphs[1]

    return paragraphs[0]


def built_in_classes(module, base_class: type) -> Dict[str, type]:
    """
        This method finds the concrete subclasses of the base class in the module.

        :param module: Module of the built-in components
        :param base_class: Base class
        :return: Class name -> class, sorted by the names
    """
    return {key: value for key, value in sorted(module.__dict__.items())
            if inspect.isclass(value) and issubclass(value, base_class) and not inspect.isabstract(value)
            and value is not base_class}


# Agents

@blueprint.get("/agents")
def list_agents():
    """
        This method lists the concrete agents in 'agents' directory with their portable import paths.

        :return: Agent catalog
    """
    agents, descriptions = {}, {}

    for file_name in sorted(glob.glob("agents/**/*.py", recursive=True)):
        module_path = file_name.replace("\\", "/").removesuffix(".py").replace("/", ".").removesuffix(".__init__")

        try:
            module = importlib.import_module(module_path)
        except Exception:
            current_app.logger.exception("Skipping agent module that failed to import: %s", module_path)
            continue

        for key, value in module.__dict__.items():
            if (inspect.isclass(value) and issubclass(value, AbstractAgent) and not inspect.isabstract(value)
                    and value.__module__ == module.__name__):
                full_path = module_path + "." + key

                # Keep the short name unless another module already uses it
                name = key if agents.get(key, full_path) == full_path else full_path
                agents[name] = full_path
                descriptions[name] = description(value)

    return respond(AgentCatalog(agents=agents, descriptions=descriptions))


@blueprint.post("/agents/check")
def check_agent():
    """
        This method loads an agent class given by the user.

        :return: Checked agent
    """
    body = parse_body(ComponentPath)

    selected = load_agent_class(body.path)

    return respond(CheckedComponent(class_name=selected.__name__, path=body.path, description=description(selected)))


# Loggers

def logger_name(logger_class: type) -> str:
    """
        This method names a logger: its class name in 'nenv.logger' module, its full path otherwise.

        :param logger_class: Logger class
        :return: Logger name
    """
    if getattr(nenv.logger, logger_class.__name__, None) is logger_class:
        return logger_class.__name__

    return logger_class.__module__ + "." + logger_class.__name__


def add_logger(logger_class: type, loggers: Dict[str, LoggerInfo]) -> str:
    """
        This method adds the logger and its dependencies (recursively) to the catalog.

        :param logger_class: Logger class
        :param loggers: Logger catalog
        :return: Logger name
    """
    if not inspect.isclass(logger_class) or not issubclass(logger_class, AbstractLogger):
        raise TypeError(f"{logger_class} is not a subclass of AbstractLogger class.")

    name = logger_name(logger_class)

    if name not in loggers:
        # A subclass of a dependency also satisfies it, so each logger lists the loggers it can replace.
        provides = [logger_name(parent) for parent in logger_class.__mro__
                    if inspect.isclass(parent) and issubclass(parent, AbstractLogger) and parent is not AbstractLogger]

        loggers[name] = LoggerInfo(name=logger_class.__name__, description=description(logger_class), provides=provides)
        loggers[name].dependencies = sorted(add_logger(dependency, loggers)
                                            for dependency in logger_class.dependencies())

    return name


@blueprint.get("/loggers")
def list_loggers():
    """
        This method lists the built-in loggers with their dependencies.

        :return: Logger catalog
    """
    loggers = {}

    for logger_class in built_in_classes(nenv.logger, AbstractLogger).values():
        add_logger(logger_class, loggers)

    return respond(LoggerCatalog(loggers=loggers))


@blueprint.post("/loggers/check")
def check_logger():
    """
        This method loads a logger class given by the user, together with its dependencies.

        :return: Checked logger
    """
    body = parse_body(ComponentPath)
    selected = load_logger_class(body.path)
    loggers = {}
    name = add_logger(selected, loggers)

    return respond(CheckedLogger(class_name=selected.__name__, path=name, loggers=loggers))


# Opponent models

@blueprint.get("/opponent-models")
def list_opponent_models():
    """
        This method lists the built-in opponent models with their descriptions.

        :return: Opponent model catalog
    """
    catalog = {key: ComponentInfo(name=key, description=description(value))
               for key, value in built_in_classes(opponent_models, AbstractOpponentModel).items()}

    return respond(OpponentModelCatalog(opponent_models=catalog))


@blueprint.post("/opponent-models/check")
def check_opponent_model():
    """
        This method loads an opponent model class given by the user.

        :return: Checked opponent model
    """
    body = parse_body(ComponentPath)

    selected = load_estimator_class(body.path)

    return respond(CheckedComponent(class_name=selected.__name__, path=body.path, description=description(selected)))


# Pairing schemes

@blueprint.get("/pairing-schemes")
def list_pairing_schemes():
    """
        This method lists the built-in pairing schemes with their descriptions and the default scheme.

        :return: Pairing scheme catalog
    """
    pairing_schemes = {key: ComponentInfo(name=value().name, description=description(value))
                       for key, value in built_in_classes(nenv.PairingScheme, AbstractPairingScheme).items()}

    return respond(PairingSchemeCatalog(pairing_schemes=pairing_schemes,
                                        default=TournamentConfig.model_fields["pairing_scheme"].default))


@blueprint.post("/pairing-schemes/check")
def check_pairing_scheme():
    """
        This method loads a pairing scheme class given by the user.

        :return: Checked pairing scheme
    """
    body = parse_body(ComponentPath)
    selected = load_pairing_scheme_class(body.path)

    return respond(CheckedPairingScheme(class_name=selected.__name__, path=body.path, name=selected().name,
                                        description=description(selected)))
