"""
    **NegoLog Web API**:
        A local Flask application which serves the Web UI (``web_framework/``) and its JSON API under ``/api``. The
        requests and responses are described by the Pydantic schemas in ``api.schemas``; the routes are grouped as
        blueprints in ``api.routes``. Run it via ``python app.py``.
"""
from pathlib import Path

from flask import Flask

from api.responses import register_error_handlers
from api.routes import BLUEPRINTS
from api.security import require_local_origin
from api.state import ServerState

WEB_FRAMEWORK_DIR = Path(__file__).resolve().parents[1] / "web_framework"   # Built Web UI


def create_app() -> Flask:
    """
        This method creates the Web application with an empty server state.

        :return: Flask application
    """
    app = Flask(__name__, template_folder=WEB_FRAMEWORK_DIR, static_folder=WEB_FRAMEWORK_DIR, static_url_path="")

    app.extensions["negolog"] = ServerState()
    app.before_request(require_local_origin)

    register_error_handlers(app)

    for blueprint in BLUEPRINTS:
        app.register_blueprint(blueprint)

    return app
