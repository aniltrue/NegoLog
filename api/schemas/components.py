from typing import Dict, List

from pydantic import Field

from api.schemas.common import Response, Schema


class ComponentPath(Schema):
    """
        **Component path**:
            A class to check, given by its class name (built-in) or its full import path.
    """
    path: str = Field(min_length=1, description="Class name or full import path, e.g., 'my_agents.MyAgent'.")


class ComponentInfo(Schema):
    """
        **Component information**:
            Name and description of a built-in component.
    """
    name: str = Field(description="Name of the component.")
    description: str = Field(default="", description="First paragraph of its docstring.")


class LoggerInfo(Schema):
    """
        **Logger information**:
            A logger with its dependencies. A logger also provides its parent loggers, since a subclass satisfies a
            dependency on its parent.
    """
    name: str = Field(description="Class name of the logger.")
    description: str = Field(default="", description="First paragraph of its docstring.")
    dependencies: List[str] = Field(default=[], description="Loggers required by this logger.")
    provides: List[str] = Field(default=[], description="This logger and its parent loggers.")


class AgentCatalog(Response):
    """
        **Agent catalog**:
            The built-in agents in 'agents' module.
    """
    agents: Dict[str, str] = Field(description="Agent name -> full import path.")
    descriptions: Dict[str, str] = Field(default={}, description="Agent name -> first paragraph of its docstring.")


class LoggerCatalog(Response):
    """
        **Logger catalog**:
            The built-in loggers in 'nenv.logger' module.
    """
    loggers: Dict[str, LoggerInfo] = Field(description="Logger name -> logger information.")


class OpponentModelCatalog(Response):
    """
        **Opponent model catalog**:
            The built-in opponent models in 'opponent_models' module.
    """
    opponent_models: Dict[str, ComponentInfo] = Field(description="Class name -> opponent model information.")


class PairingSchemeCatalog(Response):
    """
        **Pairing scheme catalog**:
            The built-in pairing schemes in 'nenv.PairingScheme' module.
    """
    pairing_schemes: Dict[str, ComponentInfo] = Field(description="Class name -> pairing scheme information.")
    default: str = Field(description="Default pairing scheme of the tournament configuration.")


class CheckedComponent(Response):
    """
        **Checked component**:
            A component class which is loaded successfully.
    """
    class_name: str = Field(description="Name of the loaded class.")
    path: str = Field(description="Given class name or import path.")
    description: str = Field(default="", description="First paragraph of its docstring.")


class CheckedLogger(CheckedComponent):
    """
        **Checked logger**:
            A loaded logger with its dependencies.
    """
    loggers: Dict[str, LoggerInfo] = Field(description="The logger and its dependencies (recursively).")


class CheckedPairingScheme(CheckedComponent):
    """
        **Checked pairing scheme**:
            A loaded pairing scheme with its description.
    """
    name: str = Field(description="Name of the pairing scheme.")
