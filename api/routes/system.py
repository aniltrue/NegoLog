import os

from flask import Blueprint, render_template

from nenv.utils.OSUtils import open_folder
from api.responses import parse_body, respond
from api.schemas.common import Response
from api.schemas.system import FolderPath
from api.state import get_state

blueprint = Blueprint("system", __name__)


@blueprint.get("/")
def index():
    """
        This method serves the Web UI.

        :return: Web UI page
    """
    return render_template("index.html")


@blueprint.post("/api/folders/open")
def open_result_folder():
    """
        This method opens a domain or result folder in the file manager. Other folders cannot be opened.

        :return: Response
    """
    requested = os.path.realpath(os.path.join(os.getcwd(), parse_body(FolderPath).path))
    state = get_state()

    with state.lock:
        result_dirs = [str(tournament.result_dir) for tournament in state.tournaments.values()]

    roots = [os.path.realpath(root) for root in ["domains", "results", *result_dirs]]

    if not os.path.isdir(requested) or not any(os.path.commonpath([requested, root]) == root for root in roots):
        raise ValueError("Only domain and tournament result folders can be opened.")

    open_folder(requested)

    return respond(Response())
