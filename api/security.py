from ipaddress import ip_address
from typing import Tuple
from urllib.parse import urlsplit

from flask import request

from api.responses import error_response


def parse_origin(value: str) -> Tuple[str, str, int]:
    """
        This method parses an HTTP origin without accepting credentials or URL suffixes.

        :param value: Origin, e.g., 'http://127.0.0.1:5000'
        :return: Scheme, host and port
    """
    parsed = urlsplit(value)

    if parsed.scheme not in {"http", "https"}:
        raise ValueError("Invalid origin scheme.")

    if parsed.username is not None or parsed.password is not None:
        raise ValueError("Origins cannot contain credentials.")

    if parsed.path or parsed.query or parsed.fragment:
        raise ValueError("Origins cannot contain a path, query or fragment.")

    return parsed.scheme, parsed.hostname, parsed.port or (443 if parsed.scheme == "https" else 80)


def require_local_origin():
    """
        This method rejects the requests of other hosts and browser origins before any plugin import or file action.
        The Web UI is a local tool: it is served from the loopback address, and only its own pages may call the API.

        :return: Error response (403), or None to continue
    """
    try:
        expected = parse_origin(f"{request.scheme}://{request.host}")

        if expected[1] != "localhost" and not ip_address(expected[1]).is_loopback:
            raise ValueError("The Web interface requires a loopback host.")

        origin = request.headers.get("Origin")

        if origin is not None and parse_origin(origin) != expected:
            raise ValueError("The browser origin must match this Web interface.")

        if request.headers.get("Sec-Fetch-Site") in {"cross-site", "same-site"}:
            raise ValueError("The browser request must come from this origin.")
    except (ValueError, TypeError):
        return error_response("Use the local Web interface from its own origin.", 403)

    return None
