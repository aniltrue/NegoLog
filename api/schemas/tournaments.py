from pathlib import Path
from typing import Annotated, Any, Dict, List, Literal, Union

from pydantic import AfterValidator, ConfigDict, Field, model_validator

from api.schemas.common import Response, Schema, SelectBool

CONFIGURATION_DIR = "tournament_configurations"


def configuration_file(value: str) -> str:
    """
        This method checks that the path is a YAML file directly inside the configuration directory.

        :param value: Path of the configuration file
        :return: Path of the configuration file (with forward slashes)
    """
    path = Path(value)

    if path.suffix != ".yaml" or path.resolve().parent != Path(CONFIGURATION_DIR).resolve() or path.is_symlink():
        raise ValueError(f"Select a YAML file directly inside {CONFIGURATION_DIR}.")

    return path.as_posix()


ConfigurationFile = Annotated[str, AfterValidator(configuration_file)]  #: e.g., 'tournament_configurations/x.yaml'


# Requests

class CreateConfigurationRequest(Schema):
    """
        **New configuration**:
            A tournament configuration (validated by 'TournamentConfig') with the name of its file.
    """
    config: Dict[str, Any] = Field(description="Fields of 'TournamentConfig' and 'name' of the file.")


class RemoveConfigurationRequest(Schema):
    """
        **Configuration removal**:
            A configuration file to remove.
    """
    name: ConfigurationFile = Field(description="Path of the configuration file.")


class StartTournamentRequest(Schema):
    """
        **Tournament start**:
            A configuration file to run, continue or replay.
    """
    path: ConfigurationFile = Field(description="Path of the configuration file.")
    continue_tournament: SelectBool = Field(default=False, alias="continue",
                                            description="Run only the missing negotiations.")
    replay: SelectBool = Field(default=False, description="Replay the sessions from the session logs.")

    @model_validator(mode="after")
    def check_mode(self) -> "StartTournamentRequest":
        """
            This method checks that the tournament is not continued and replayed together.

            :return: The request
        """
        if self.continue_tournament and self.replay:
            raise ValueError("A tournament cannot be continued and replayed together.")

        return self


class StopTournamentRequest(Schema):
    """
        **Tournament stop**:
            A tournament to stop (if it runs) or to remove from the list.
    """
    path: str = Field(min_length=1, description="Path of its configuration file.")


# Responses

class ConfigurationInfo(Schema):
    """
        **Configuration information**:
            A configuration file with its fields (and their defaults) and the state of its previous results.
    """
    model_config = ConfigDict(extra="allow")

    name: str = Field(description="Path of the configuration file.")
    resumable: bool = Field(description="Whether the tournament log exists, i.e., it can be continued.")
    replayable: bool = Field(description="Whether session logs exist, i.e., it can be replayed.")


class InvalidConfiguration(Schema):
    """
        **Invalid configuration**:
            A configuration file which cannot be loaded.
    """
    name: str = Field(description="Path of the configuration file.")
    error_message: str = Field(alias="errorMessage", description="Reason.")


class ConfigurationList(Response):
    """
        **Configuration list**:
            The configuration files in the configuration directory.
    """
    settings: List[ConfigurationInfo] = Field(description="Valid configurations.")
    invalid_settings: List[InvalidConfiguration] = Field(alias="invalidSettings", description="Invalid files.")


class TournamentStatus(Schema):
    """
        **Tournament status**:
            Progress of a tournament started from the Web UI.
    """
    name: str = Field(description="Path of its configuration file.")
    status: Literal["Pending", "Active", "Finish", "Cancelled", "Error"] = Field(description="Status.")
    completed_percentage: str = Field(description="Completed negotiations, e.g., '12.50 %'.")
    estimated_remaining_time: str = Field(description="Estimated remaining time, or 'TBD'.")
    elapsed_time: str = Field(description="Elapsed time.")
    current: Union[None, str] = Field(description="Current negotiation.")
    start_time: str = Field(description="Start time, or 'TBD'.")
    last_update: str = Field(description="Time of the last update, or 'TBD'.")
    error_message: Union[None, str] = Field(alias="errorMessage", description="Failure of the tournament.")
    result_dir: str = Field(description="Result directory.")
    full_result_dir: str = Field(description="Absolute path of the result directory.")


class TournamentList(Response):
    """
        **Tournament list**:
            The tournaments started from the Web UI.
    """
    tournaments: List[TournamentStatus] = Field(description="Tournaments.")


class StopResponse(Response):
    """
        **Stopped tournament**:
            Result of a stop request.
    """
    stopping: bool = Field(description="Whether the tournament is still shutting down (listed as cancelled).")
