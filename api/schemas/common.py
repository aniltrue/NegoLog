from typing import Annotated, Union

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

from domain_generator import CatalogManager

MAX_NAMED_ITEMS = 26            # Issues and values are lettered A-Z.
MAX_GENERATED_DOMAINS = 100     # Maximum number of domains generated in a single request
MAX_DOMAIN_SIZE = 100000        # Maximum number of bids of a generated domain


def not_boolean(value):
    """
        This method rejects booleans for numeric fields, since Pydantic would read them as 0 and 1.

        :param value: Given value
        :return: Given value
    """
    if isinstance(value, bool):
        raise ValueError("Expected a number, not a boolean.")

    return value


def select_boolean(value):
    """
        This method accepts JSON booleans and the "true" / "false" strings of the HTML selects.

        :param value: Given value
        :return: Boolean value
    """
    if isinstance(value, str) and value in {"true", "false"}:
        return value == "true"

    if not isinstance(value, bool):
        raise ValueError("Expected true or false.")

    return value


Number = Annotated[float, BeforeValidator(not_boolean), Field(allow_inf_nan=False)]     #: Finite number (or its text)

Count = Annotated[int, BeforeValidator(not_boolean)]                    #: Integer (or its text), not a fraction

SelectBool = Annotated[bool, BeforeValidator(select_boolean)]           #: Boolean or "true" / "false"

DomainName = Annotated[str, BeforeValidator(CatalogManager.domain_name)]               #: Portable domain name, e.g., "Holiday" for domainHoliday

Namespace = Annotated[Union[None, str], BeforeValidator(CatalogManager.namespace_name)]   #: Namespace, e.g., "A/B" for domains/A/B/, or None


class Schema(BaseModel):
    """
        **Base schema**:
            The fields are named in Python style; the JSON keys of the API are given as their aliases when they
            differ. Both names are accepted, and the responses use the aliases.
    """
    model_config = ConfigDict(extra="forbid", validate_by_name=True, validate_by_alias=True, serialize_by_alias=True)


class Response(Schema):
    """
        **Response**:
            Base of all API responses.
    """
    error: bool = Field(default=False, description="Whether the request failed.")


class ErrorResponse(Response):
    """
        **Error response**:
            Returned when a request fails.
    """
    error: bool = Field(default=True, description="Always true.")
    error_message: str = Field(alias="errorMessage", description="Reason of the failure.")


class MessageResponse(Response):
    """
        **Message response**:
            A successful response with a message for the user.
    """
    message: str = Field(description="Message for the user.")
