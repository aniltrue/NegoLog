import argparse
import os.path
import sys
import warnings
from typing import get_args, get_origin, Literal
import yaml
import nenv
from nenv.utils.TournamentConfig import TournamentConfig, load_tournament_config

if not sys.warnoptions:
    warnings.simplefilter("ignore", category=DeprecationWarning)
    warnings.simplefilter("ignore", category=FutureWarning)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run a NegoLog tournament. The arguments override the values in "
                                                 "the YAML file.",
                                     epilog="Example: python run.py tournament_configurations/quickstart.yaml "
                                            "--repeat 2")
    parser.add_argument("config", nargs="?", help="Path to the tournament configuration (YAML) file.")

    for name, field in TournamentConfig.model_fields.items():  # Each configuration field is a CLI argument
        key = field.alias or name  # Only 'continue' has an alias since it is a Python keyword
        flag = "--" + key.replace("_", "-")

        if get_origin(field.annotation) is list:
            parser.add_argument(flag, dest=key, nargs="+", default=argparse.SUPPRESS, help=field.description)
        elif field.annotation is bool:
            parser.add_argument(flag, dest=key, action=argparse.BooleanOptionalAction,
                                default=argparse.SUPPRESS, help=field.description)
        elif get_origin(field.annotation) is Literal:
            parser.add_argument(flag, dest=key, choices=get_args(field.annotation),
                                default=argparse.SUPPRESS, help=field.description)
        elif field.annotation is str or get_origin(field.annotation) is type:  # Class names are strings
            parser.add_argument(flag, dest=key, default=argparse.SUPPRESS, help=field.description)
        else:  # Numbers and 'null' are parsed as in YAML
            parser.add_argument(flag, dest=key, type=yaml.safe_load, default=argparse.SUPPRESS,
                                help=field.description)

    arguments = vars(parser.parse_args())
    tournament_configuration_path = arguments.pop("config")

    if tournament_configuration_path is not None and not os.path.exists(tournament_configuration_path):
        print(f"File ({tournament_configuration_path}) cannot be found!")

        exit(1)

    try:
        configuration = load_tournament_config(tournament_configuration_path or {}, arguments)
        tournament = nenv.Tournament(configuration)
        nenv.utils.set_drawing_format(configuration.drawing_format)
        tournament.run()
    except Exception as exc:
        print(f"Tournament failed: {exc}", file=sys.stderr)
        sys.exit(1)
