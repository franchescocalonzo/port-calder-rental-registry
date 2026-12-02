"""The one place that builds API error responses (docs/BACKEND.md section 5.0).

Every error, from our own services or from the framework, leaves the API as:
{"error": {"code": ..., "message": ..., "request_id": ..., "fields": {...}}}
"""
import logging
import math
from collections import namedtuple

from django.core.exceptions import PermissionDenied
from django.http import Http404
from rest_framework import exceptions as drf_exceptions
from rest_framework.response import Response

from registry.logs import current_request_id, log_event

# Key used for a problem that belongs to the whole form, not to one field.
NON_FIELD_ERRORS_KEY = "non_field_errors"

VALIDATION_MESSAGE = "Please correct the highlighted fields."
UNREADABLE_BODY_MESSAGE = "The request body could not be read."
NOT_AUTHENTICATED_MESSAGE = "Sign in to continue."
PERMISSION_DENIED_MESSAGE = "You do not have permission to do this."
NOT_FOUND_MESSAGE = "The requested item was not found."
METHOD_NOT_ALLOWED_MESSAGE = "This method is not allowed here."
PAYLOAD_TOO_LARGE_MESSAGE = "The file is larger than 1 MB."
THROTTLED_MESSAGE ="Too many attempts. Please wait a moment and try again."
SERVER_ERROR_MESSAGE = "Something went wrong on our side. Please try again."

ErrorDescription = namedtuple("ErrorDescription", "status code message fields")


class ServiceValidationError(Exception):
    """Raised by services when input is invalid. Carries a list of messages per field."""

    def __init__(self, fields, message=VALIDATION_MESSAGE):
        super().__init__(message)
        self.fields = fields
        self.message = message


class RecordNotFound(Exception):
    """Raised by services when the fee, property or other record asked for does not exist."""


class PayloadTooLarge(Exception):
    """Raised by services when an uploaded file is bigger than the allowed size."""


# Errors we expect and map to a normal response. Anything else is a bug and gets logged.
EXPECTED_EXCEPTIONS = (
    drf_exceptions.APIException,
    Http404,
    PermissionDenied,
    ServiceValidationError,
    RecordNotFound,
    PayloadTooLarge,
)


def error_body(code, message, fields=None):
    """Builds the standard error dictionary, including the current request id."""
    body = {"code": code, "message": message, "request_id": current_request_id.get()}
    if fields:
        body["fields"] = fields
    return {"error": body}


def messages_as_list(value):
    """Turns a single message, a list or a dictionary of messages into a list of text."""
    if isinstance(value, dict):
        value = list(value.values())
    if isinstance(value, (list, tuple)):
        return [str(item) for item in value]
    return [str(value)]


def collect_field_messages(detail):
    """Turns DRF validation details into {field: [messages]}."""
    if isinstance(detail, dict):
        return {str(field): messages_as_list(value) for field, value in detail.items()}
    return {NON_FIELD_ERRORS_KEY: messages_as_list(detail)}


def describe_exception(exc):
    """Maps an exception to the status, code, message and fields of the response."""
    if isinstance(exc, ServiceValidationError):
        return ErrorDescription(400, "validation_error", exc.message, exc.fields)
    if isinstance(exc, drf_exceptions.ValidationError):
        return ErrorDescription(400, "validation_error", VALIDATION_MESSAGE, collect_field_messages(exc.detail))
    if isinstance(exc, drf_exceptions.ParseError):
        return ErrorDescription(400, "validation_error", UNREADABLE_BODY_MESSAGE, None)
    if isinstance(exc, (drf_exceptions.NotAuthenticated, drf_exceptions.AuthenticationFailed)):
        return ErrorDescription(401, "not_authenticated", NOT_AUTHENTICATED_MESSAGE, None)
    if isinstance(exc, (drf_exceptions.PermissionDenied, PermissionDenied)):
        return ErrorDescription(403, "permission_denied", PERMISSION_DENIED_MESSAGE, None)
    if isinstance(exc, (drf_exceptions.NotFound, Http404, RecordNotFound)):
        return ErrorDescription(404, "not_found", NOT_FOUND_MESSAGE, None)
    if isinstance(exc, PayloadTooLarge):
        return ErrorDescription(413, "payload_too_large", PAYLOAD_TOO_LARGE_MESSAGE, None)
    if isinstance(exc, drf_exceptions.MethodNotAllowed):
        return ErrorDescription(405, "method_not_allowed", METHOD_NOT_ALLOWED_MESSAGE, None)
    if isinstance(exc, drf_exceptions.Throttled):
        return ErrorDescription(429, "throttled", THROTTLED_MESSAGE, None)
    if isinstance(exc, drf_exceptions.APIException):
        return ErrorDescription(exc.status_code, exc.default_code, str(exc.detail), None)
    return ErrorDescription(500, "server_error", SERVER_ERROR_MESSAGE, None)


def build_response_headers(exc):
    """Returns the extra headers some errors need (Retry-After, WWW-Authenticate)."""
    headers = {}
    if isinstance(exc, drf_exceptions.Throttled) and exc.wait is not None:
        headers["Retry-After"] = str(math.ceil(exc.wait))
    auth_header = getattr(exc, "auth_header", None)
    if auth_header:
        headers["WWW-Authenticate"] = auth_header
    return headers


def log_special_cases(exc, context):
    """Logs the two errors support needs to see: throttled logins and unexpected failures."""
    request_path = context["request"].path
    if isinstance(exc, drf_exceptions.Throttled):
        log_event("auth", "throttled", logging.WARNING, reason="rate_limit", path=request_path)
    elif not isinstance(exc, EXPECTED_EXCEPTIONS):
        log_event(
            "error",
            "unhandled",
            logging.ERROR,
            exc_info=exc,
            exception=type(exc).__name__,
            path=request_path,
        )


def api_exception_handler(exc, context):
    """DRF exception handler: turns any exception in an API view into the standard response."""
    # 1. Work out what the client should see.
    description = describe_exception(exc)
    # 2. Log the cases support needs to find later.
    log_special_cases(exc, context)
    # 3. Build the response in the one standard shape.
    body = error_body(description.code, description.message, description.fields)
    return Response(body, status=description.status, headers=build_response_headers(exc))
