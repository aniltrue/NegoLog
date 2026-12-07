import glob
import os
import threading
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Dict, Union

import yaml
from flask import Blueprint, Flask, current_app

import nenv
from domain_generator import CatalogManager
from nenv.utils.LogTable import log_extension
from nenv.utils.TournamentConfig import TournamentConfig, load_tournament_config
from api.responses import parse_body, respond
from api.schemas.common import MessageResponse, Response
from api.schemas.tournaments import CONFIGURATION_DIR, ConfigurationInfo, ConfigurationList, \
    CreateConfigurationRequest, InvalidConfiguration, RemoveConfigurationRequest, StartTournamentRequest, \
    StopResponse, StopTournamentRequest, TournamentList, TournamentStatus
from api.state import ServerState, get_state

blueprint = Blueprint("tournaments", __name__, url_prefix="/api")

TIME_FORMAT = "%Y-%m-%d %H:%M:%S"


def read_configuration(source: Union[str, Path, Dict]) -> Dict:
    """
        This method reads a configuration, and converts the "true" / "false" strings of the older Web UI into booleans.

        :param source: Path of the YAML file or the configuration
        :return: Configuration
    """
    if isinstance(source, (str, Path)):
        with open(source, encoding="utf-8") as stream:
            source = yaml.safe_load(stream)

    if not isinstance(source, dict):
        raise ValueError("Tournament configuration must be a mapping.")

    config = dict(source)

    for field in ["shuffle", "self_negotiation", "learning"]:
        if isinstance(config.get(field), str) and config[field] in {"true", "false"}:
            config[field] = config[field] == "true"

    return config


def run_tournament(app: Flask, state: ServerState, path: str, tournament: nenv.Tournament):
    """
        This method runs the tournament in the background, and releases the run slot even if the tournament fails.

        :param app: Flask application (to log the failure)
        :param state: Server state
        :param path: Path of the configuration file
        :param tournament: Tournament
        :return: Nothing
    """
    try:
        tournament.run()
    except Exception as error:
        tournament.failure = str(error) or type(error).__name__
        app.logger.exception("Tournament failed: %s", path)
    finally:
        with state.lock:
            state.running.discard(path)


# Configurations

@blueprint.get("/configurations")
def list_configurations():
    """
        This method lists the configuration files. The invalid files are reported separately, so they do not hide the
        valid ones.

        :return: Configuration list
    """
    defaults = {name: field.default for name, field in TournamentConfig.model_fields.items()
                if not field.is_required() and name not in {"continue_tournament", "replay"}}
    settings, invalid = [], []

    for path in sorted(Path(CONFIGURATION_DIR).glob("*.yaml")):
        try:
            config = read_configuration(path)
            configuration = load_tournament_config(config)
            tournament = nenv.Tournament(configuration)

            resumable = os.path.isfile(tournament.results_path())
            replayable = bool(glob.glob(os.path.join(glob.escape(configuration.result_dir), "sessions",
                                                     "*" + log_extension(configuration.log_format))))

            settings.append(ConfigurationInfo(**dict(defaults, **config, name=path.as_posix(), resumable=resumable,
                                                     replayable=replayable)))
        except Exception as error:
            invalid.append(InvalidConfiguration(name=str(path), error_message=str(error)))

    return respond(ConfigurationList(settings=settings, invalid_settings=invalid))


@blueprint.post("/configurations")
def create_configuration():
    """
        This method validates the configuration and saves it as a YAML file in the configuration directory.

        :return: Message
    """
    config = read_configuration(parse_body(CreateConfigurationRequest).config)
    name = config.pop("name", None)

    if not name:
        raise ValueError("Enter the name of the configuration.")

    name = CatalogManager.domain_name(name).replace(" ", "_")

    nenv.Tournament(load_tournament_config(config))

    root = Path(CONFIGURATION_DIR)
    root.mkdir(exist_ok=True)
    file_path = root / (name + ".yaml")

    # Write a staged file first, so a failure never leaves a broken configuration
    with TemporaryDirectory(prefix=".configuration-", dir=root) as temporary:
        staged = Path(temporary) / file_path.name
        staged.write_text(yaml.safe_dump(config), encoding="utf-8")
        staged.replace(file_path)

    return respond(MessageResponse(message=f"Tournament settings saved: {file_path}"))


@blueprint.delete("/configurations")
def delete_configuration():
    """
        This method removes a configuration file.

        :return: Response
    """
    Path(parse_body(RemoveConfigurationRequest).name).unlink(missing_ok=True)

    return respond(Response())


# Tournaments

@blueprint.get("/tournaments")
def list_tournaments():
    """
        This method reports the status of the tournaments started from the Web UI.

        :return: Tournament list
    """
    state = get_state()

    with state.lock:
        snapshot = list(state.tournaments.items())

    tournaments = []

    for name, tournament in snapshot:
        process = tournament.tournament_process

        status = ("Error" if tournament.failure else "Cancelled" if tournament.killed else
                  "Active" if process.is_active else "Finish" if process.is_completed else "Pending")

        tournaments.append(TournamentStatus(
            name=name,
            status=status,
            completed_percentage="%.2f %%" % (process.completed_percentage * 100.),
            estimated_remaining_time=str(process.estimated_remaining_time)
                if process.estimated_remaining_time is not None else "TBD",
            elapsed_time=str(process.elapsed_time),
            current=process.current_session,
            start_time=process.start_datetime.strftime(TIME_FORMAT) if process.start_datetime else "TBD",
            last_update=process.last_update_datetime.strftime(TIME_FORMAT) if process.last_update_datetime else "TBD",
            error_message=tournament.failure,
            result_dir=str(tournament.result_dir),
            full_result_dir=os.path.join(os.getcwd(), tournament.result_dir)))

    return respond(TournamentList(tournaments=tournaments))


@blueprint.post("/tournaments")
def start_tournament():
    """
        This method starts a tournament in the background. Only one tournament can run at a time, and not during a
        domain operation.

        :return: Response
    """
    body = parse_body(StartTournamentRequest)
    state = get_state()

    with state.lock:
        state.require_idle()

        configuration = load_tournament_config(read_configuration(body.path),
                                               {"continue": body.continue_tournament, "replay": body.replay})
        tournament = nenv.Tournament(configuration)
        nenv.utils.set_drawing_format(configuration.drawing_format)

        state.tournaments[body.path] = tournament
        state.running.add(body.path)

        try:
            threading.Thread(target=run_tournament, args=(current_app._get_current_object(), state, body.path,
                                                          tournament), daemon=True).start()
        except Exception:
            state.running.discard(body.path)
            del state.tournaments[body.path]
            raise

    return respond(Response())


@blueprint.delete("/tournaments")
def stop_tournament():
    """
        This method stops a running tournament (it is listed as cancelled until it shuts down), or removes a stopped
        one from the list.

        :return: Whether the tournament is still shutting down
    """
    path = parse_body(StopTournamentRequest).path
    state = get_state()

    with state.lock:
        if path not in state.tournaments:
            raise ValueError("Unknown tournament.")

        stopping = path in state.running

        if stopping:
            state.tournaments[path].killed = True
        else:
            del state.tournaments[path]

    return respond(StopResponse(stopping=stopping))
