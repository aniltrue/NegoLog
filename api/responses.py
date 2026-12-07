from typing import Type, TypeVar

from flask import Flask, current_app, jsonify, request
from pydantic import ValidationError
from werkzeug.exceptions import HTTPException

from api.schemas.common import ErrorResponse, Response, Schema

RequestSchema = TypeVar("RequestSchema", bound=Schema)


def parse_body(schema: Type[RequestSchema]) -> RequestSchema:
    """
        This method validates the JSON body of the request.

        :param schema: Schema of the request body
        :return: Validated request body
    """
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        raise ValueError("Request must contain a JSON object.")

    return schema.model_validate(data)


def respond(response: Response, status: int = 200):
    """
        This method converts a response schema into a JSON response.

        :param response: Response schema
        :param status: HTTP status code
        :return: Flask response
    """
    return jsonify(response.model_dump(mode="json")), status


def error_response(message: str, status: int):
    """
        This method creates an error response.

        :param message: Reason of the failure
        :param status: HTTP status code
        :return: Flask response
    """
    return respond(ErrorResponse(error_message=message), status)


def validation_message(error: ValidationError) -> str:
    """
        This method summarizes a validation error in a single line, e.g., "numberOfIssues: Input should be ...".

        :param error: Validation error
        :return: Message
    """
    messages = []

    for detail in error.errors():
        message = detail["msg"].removeprefix("Value error, ").rstrip(".")
        location = ".".join(str(item) for item in detail["loc"])

        messages.append(f"{location}: {message}" if location else message)

    return "; ".join(messages) + "."


def register_error_handlers(app: Flask):
    """
        This method converts the errors of the routes into error responses: 400 for invalid requests, the status of
        HTTP errors (e.g., 404) and 500 for the others.

        :param app: Flask application
        :return: Nothing
    """
    @app.errorhandler(ValidationError)
    def handle_validation_error(error: ValidationError):
        return error_response(validation_message(error), 400)

    @app.errorhandler(HTTPException)
    def handle_http_error(error: HTTPException):
        return error_response(error.description, error.code)

    @app.errorhandler(Exception)
    def handle_error(error: Exception):
        if isinstance(error, (ValueError, TypeError, KeyError, FileNotFoundError)):
            return error_response(str(error), 400)

        current_app.logger.exception("Request failed: %s", request.path)

        return error_response(str(error) or type(error).__name__, 500)
