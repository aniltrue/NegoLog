import glob
import math
import os
from pathlib import Path
from typing import Annotated, Dict, List, Literal, Type, Union

import yaml
from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, StrictBool, StrictFloat, StrictInt, \
    field_validator, model_validator

from domain_generator.BundleModel import BundleModel
from nenv.Agent import AbstractAgent
from nenv.OpponentModel import AbstractOpponentModel
from nenv.Preference import domain_folder, is_domain_folder
from nenv.logger import AbstractLogger
from nenv.PairingScheme import AbstractPairingScheme
from nenv.utils.DynamicImport import load_agent_class, load_estimator_class, load_logger_class, \
    load_pairing_scheme_class
from nenv.utils.LogTable import LogFormat, DEFAULT_LOG_FORMAT


def domain_identifiers(values) -> List[str]:
    """
        This method converts the domain identifiers into domain names. An identifier is either a domain name (or number)
        or a namespace (e.g., *A/B* for *domains/A/B/*). A namespace adds all its domains and the domains of all its
        sub-namespaces (e.g., *A/B* and *A/B/C*), in the order of their folders.

        :param values: List of domain names and namespaces
        :return: List of domain names
    """
    if not isinstance(values, list):
        return values  # Rejected by the field type

    names = []

    for value in values:
        if isinstance(value, bool) or not isinstance(value, (str, int)):
            raise ValueError("Domain identifiers must be strings or integers.")

        value = str(value)
        levels = value.strip("/").split("/")

        if not value.strip() or any(char in value for char in "\\\0") or any(not level.strip() for level in levels):
            raise ValueError("Domain identifiers must be nonempty domain names or namespaces (e.g., 'A/B').")

        folder = os.path.join("domains", *levels)

        if os.path.isdir(folder) and not is_domain_folder(folder):  # Namespace
            paths = sorted(path for path in glob.glob(os.path.join(glob.escape(folder), "**", "domain*"), recursive=True)
                           if is_domain_folder(path))

            if len(paths) == 0:
                raise ValueError(f"Namespace ({value}) has no domain.")

            names.extend(os.path.basename(path)[len("domain"):] for path in paths)
        elif "/" not in value and domain_folder(value) is not None:
            names.append(value)
        else:
            raise ValueError(f"Domain or namespace ({value}) cannot be found in 'domains' directory.")

    return names


class TournamentConfig(BaseModel):
    """
        **Tournament configuration**:
            It validates the tournament settings given via a YAML file, CLI arguments or Web UI. The field names
            are the keys of the YAML file, except *continue_tournament* whose key is *continue* (i.e., a Python
            keyword).
    """
    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)

    agents: List[Type[AbstractAgent]] = Field(
        min_length=1,
        description="Class names of the agents. Either a class name in 'agents' module or a full path to the class.")
    domains: Annotated[List[str], BeforeValidator(domain_identifiers)] = Field(
        default=[],
        description="Domain names or namespaces (e.g., 'A/B') in 'domains' directory. A namespace adds all its "
                    "domains, including the domains of its sub-namespaces. Either domains or a bundle must be given.")
    bundle: Union[None, BundleModel] = Field(
        default=None,
        description="Domain bundle (see 'domain_generator.BundleModel') generated when the tournament starts, given "
                    "as a mapping or a path to the bundle (YAML) file, instead of the domains. The generated "
                    "domains are placed into the namespace of the tournament name (i.e., the last folder of "
                    "'result_dir') if the bundle has no namespace. 'continue' and 'replay' use the domains of the "
                    "previous run instead of generating again. 'null' for no bundle.")
    loggers: List[Type[AbstractLogger]] = Field(
        default=[],
        description="Class names of the loggers. Either a class name in 'nenv.logger' module or a full path to "
                    "the class.")
    estimators: List[Type[AbstractOpponentModel]] = Field(
        default=[],
        description="Class names of the opponent models. Either a class name in 'opponent_models' module or a "
                    "full path to the class.")
    pairing_scheme: Type[AbstractPairingScheme] = Field(
        default="RoundRobin", validate_default=True,
        description="Class name of the pairing scheme. Either a class name in 'nenv.PairingScheme' module or a full "
                    "path to the class.")
    deadline_time: Union[None, StrictInt, StrictFloat] = Field(
        default=None,
        description="Time-based deadline in seconds. 'null' for no time-based deadline.")
    deadline_round: Union[None, StrictInt] = Field(
        default=None, gt=0,
        description="Round-based deadline. 'null' for no round-based deadline.")
    self_negotiation: StrictBool = Field(
        default=False,
        description="Whether an agent negotiates with itself.")
    repeat: StrictInt = Field(
        default=1, gt=0,
        description="Number of times an agent negotiates with another agent in the same domain.")
    learning: StrictBool = Field(
        default=False,
        description="Whether the agents can learn across the sessions (i.e., repeated negotiation). If True, each "
                    "agent gets the opponent name in 'initiate' and 'terminate', and its own storage directory "
                    "('storage_dir', i.e., 'agent_storage/<tournament name>/<agent name>/') to keep its data between "
                    "the sessions. Otherwise, the opponent name and 'storage_dir' are None. The storage of the "
                    "tournament is deleted when the tournament starts, except 'continue' and 'replay'. Note that "
                    "the parallel workers ('n_worker') run the sessions of an agent at the same time.")
    result_dir: str = Field(
        default="results/", min_length=1,
        description="Directory where the results are logged.")
    clean_result_dir: StrictBool = Field(
        default=True,
        description="Whether the result directory is deleted before the tournament starts. It is never deleted for "
                    "'continue' and 'replay'. If False and the directory is not empty, the user is asked to confirm "
                    "(Y/N) via the console. Therefore, False is not recommended for the Web UI.")
    seed: Union[None, StrictInt] = Field(
        default=None, ge=0, lt=2 ** 32,
        description="Random seed for built-in Python random and NumPy. Each session has its own seed generated from "
                    "it, so the results do not depend on the order of the sessions. 'null' for no seed.")
    shuffle: StrictBool = Field(
        default=False,
        description="Whether the order of the sessions is shuffled.")
    continue_tournament: StrictBool = Field(
        default=False, alias="continue",
        description="Whether the tournament continues from the tournament log (i.e., 'results' file in 'log_format') "
                    "in the result directory instead of cleaning it. Only the missing negotiations are run.")
    replay: StrictBool = Field(
        default=False,
        description="Whether the sessions are replayed from the session logs in the result directory without running "
                    "the agents. The opponent models and loggers regenerate the session logs and the tournament log. A "
                    "session without log is run normally.")
    drawing_format: Literal["matplotlib-PNG", "matplotlib-SVG", "plotly"] = Field(
        default="matplotlib-PNG",
        description="Drawing format of the logger graphs.")
    log_format: LogFormat = Field(
        default=DEFAULT_LOG_FORMAT,
        description="File format of the session and tournament logs: 'CSV' (default, separated by ','), "
                    "'CSV-Semicolon' (separated by ';'), 'Parquet' (fastest) or 'Excel' (a sheet for each namespace). "
                    "'continue' and 'replay' read the logs in this format.")
    n_worker: StrictInt = Field(
        default=1,
        description="Number of worker processes to run the sessions in parallel. 1 runs the sessions one by one "
                    "without any worker process. A negative value counts from all threads of the machine: -1 uses "
                    "all threads, -2 leaves one thread idle, -3 leaves two threads idle, and so on. -3 or -4 is "
                    "recommended, so that the OS and the main process keep some threads. More workers do not "
                    "guarantee a speed-up, since the agents and libraries (e.g., NumPy, SciPy, scikit-learn) may use "
                    "several threads themselves; one or a few (e.g., 4-8) workers may be as fast. Note that the busy "
                    "threads may affect the sessions with a time-based deadline.")

    @property
    def tournament_name(self) -> str:
        """
            The name of the tournament, i.e., the last folder of the result directory (e.g., *tournament_example* for
            *results/tournament_example/*).

            :return: Tournament name
        """
        return os.path.basename(os.path.normpath(self.result_dir))

    @field_validator("agents", mode="before")
    @classmethod
    def load_agents(cls, value: list) -> list:
        """
            This method loads the agent classes given as class names or full paths. The given classes are kept.

            :param value: List of class names, full paths or classes
            :return: List of agent classes
        """
        if not isinstance(value, list):  # Pydantic rejects it
            return value

        return [load_agent_class(class_path) if isinstance(class_path, str) else class_path for class_path in value]

    @field_validator("loggers", mode="before")
    @classmethod
    def load_loggers(cls, value: list) -> list:
        """
            This method loads the logger classes given as class names or full paths. The given classes are kept.

            :param value: List of class names, full paths or classes
            :return: List of logger classes
        """
        if not isinstance(value, list):  # Pydantic rejects it
            return value

        return [load_logger_class(class_path) if isinstance(class_path, str) else class_path for class_path in value]

    @field_validator("estimators", mode="before")
    @classmethod
    def load_estimators(cls, value: list) -> list:
        """
            This method loads the opponent model classes given as class names or full paths. The given classes are kept.

            :param value: List of class names, full paths or classes
            :return: List of opponent model classes
        """
        if not isinstance(value, list):  # Pydantic rejects it
            return value

        return [load_estimator_class(class_path) if isinstance(class_path, str) else class_path for class_path in value]

    @field_validator("pairing_scheme", mode="before")
    @classmethod
    def load_pairing_scheme(cls, value):
        """
            This method loads the pairing scheme class given as a class name or full path. The given class is kept.

            :param value: Class name, full path or class
            :return: Pairing scheme class
        """
        return load_pairing_scheme_class(value) if isinstance(value, str) else value

    @field_validator("bundle", mode="before")
    @classmethod
    def load_bundle(cls, value):
        """
            This method reads the domain bundle given as a path to the bundle (YAML) file. The given mappings and
            bundles are kept. Pydantic validates the mapping.

            :param value: Path, mapping, bundle or None
            :return: Mapping, domain bundle or None
        """
        if not isinstance(value, (str, Path)):  # Pydantic validates it
            return value

        if not os.path.isfile(value):
            raise ValueError(f"Domain bundle file ({value}) cannot be found.")

        with open(value, encoding="utf-8") as stream:
            return yaml.safe_load(stream)

    @field_validator("agents", "domains", "loggers", "estimators")
    @classmethod
    def remove_duplicates(cls, value: list) -> list:
        """
            This method removes the duplicated classes and domains by keeping the given order.

            :param value: List of classes or domain names
            :return: List without duplicates
        """
        return list(dict.fromkeys(value))

    @field_validator("deadline_time")
    @classmethod
    def check_deadline_time(cls, value: Union[None, int, float]) -> Union[None, int, float]:
        """
            This method checks the time-based deadline.

            :param value: Time-based deadline
            :return: Time-based deadline
        """
        if value is not None and (not math.isfinite(value) or value <= 0):
            raise ValueError("deadline_time must be a finite positive number.")

        return value

    @field_validator("n_worker")
    @classmethod
    def check_n_worker(cls, value: int) -> int:
        """
            This method checks the number of worker processes.

            :param value: Number of worker processes
            :return: Number of worker processes
        """
        if value == 0:
            raise ValueError("n_worker must be a positive number of workers, or a negative number counting from all "
                             "threads (-1 for all threads, -2 for all threads except one, ...).")

        return value

    @model_validator(mode="after")
    def check_deadline(self):
        """
            This method checks that at least one deadline is specified, either the domains or a domain bundle is
            given, at least two agents are given without self-negotiation, and *continue* and *replay* are not used
            together.

            :return: Configuration
        """
        if self.deadline_time is None and self.deadline_round is None:
            raise ValueError("At least one deadline must be specified.")

        if (len(self.domains) == 0) == (self.bundle is None):
            raise ValueError("Either domains or a domain bundle must be given, not both.")

        if len(self.agents) < 2 and not self.self_negotiation:
            raise ValueError("Use at least two different agents or enable self_negotiation.")

        if self.continue_tournament and self.replay:
            raise ValueError("'continue' and 'replay' cannot be used together.")

        return self

    @model_validator(mode="after")
    def default_bundle_namespace(self):
        """
            This method places the domains of the bundle into the namespace of the tournament name (i.e., the last
            folder of the result directory, e.g., *tournament_example* for *results/tournament_example/*) if the bundle
            is not given a namespace. An explicit *null* namespace is kept.

            :return: Configuration
        """
        if self.bundle is None or "namespace" in self.bundle.model_fields_set:
            return self

        bundle = BundleModel.model_validate({**self.bundle.model_dump(exclude_unset=True),
                                             "namespace": self.tournament_name})

        object.__setattr__(self, "bundle", bundle)  # The configuration is frozen

        return self


def load_tournament_config(source: Union[str, Path, Dict], overrides: Union[None, Dict] = None) -> TournamentConfig:
    """
        This method loads and validates the tournament configuration without mutating the input.

        :param source: Path to YAML file or configuration mapping
        :param overrides: Configuration values overriding the source (e.g., CLI arguments)
        :return: Tournament configuration
    """
    if isinstance(source, (str, Path)):
        with open(source, encoding="utf-8") as stream:
            source = yaml.safe_load(stream)

    if not isinstance(source, dict):
        raise ValueError("Tournament configuration must be a YAML mapping.")

    return TournamentConfig.model_validate({**source, **(overrides or {})})
