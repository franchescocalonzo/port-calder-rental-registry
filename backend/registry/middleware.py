"""Request middleware: gives every request an id and writes one log line per request."""
import logging
import secrets
import time

from registry.logs import NO_VALUE, current_request_id, current_username, log_event

HEALTH_CHECK_PATH = "/api/health/"


def new_request_id():
    """Creates a short random id such as req_8f3a2c1d9b7e."""
    return f"req_{secrets.token_hex(6)}"


def username_from_request(request):
    """Returns the signed-in username, or the empty marker when nobody is signed in."""
    user = getattr(request, "user", None)
    if user is not None and user.is_authenticated:
        return user.get_username()
    return NO_VALUE


def level_for_status(status_code):
    """Picks the log level for a response: server errors are ERROR, the rest INFO."""
    return logging.ERROR if status_code >= 500 else logging.INFO


def should_log_request(request, response):
    """Skips successful health checks, which hosts call often and would flood the logs."""
    is_health_check = request.path == HEALTH_CHECK_PATH
    return not (is_health_check and response.status_code < 400)


class RequestContextMiddleware:
    """Adds a request id to the logs and the response, and logs each request once."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        """Handles one request following the numbered steps below."""
        # 1. Give the request a new id. A client-sent id is never trusted, so the
        #    id in a response always matches the lines in our own logs.
        request_id = new_request_id()
        request.request_id = request_id
        request_id_token = current_request_id.set(request_id)
        username_token = current_username.set(NO_VALUE)
        started_at = time.monotonic()
        try:
            response = self.get_response(request)
            # 2. Send the id back, so a user can quote it to support.
            response["X-Request-ID"] = request_id
            # 3. Write one line for the request. The user is known only after the view ran.
            current_username.set(username_from_request(request))
            if should_log_request(request, response):
                self.log_request(request, response, started_at)
            return response
        finally:
            # 4. Clear the context, so the next request on this thread starts clean.
            current_request_id.reset(request_id_token)
            current_username.reset(username_token)

    def log_request(self, request, response, started_at):
        """Writes the single `request completed` line."""
        log_event(
            "request",
            "completed",
            level_for_status(response.status_code),
            method=request.method,
            path=request.path,
            status=response.status_code,
            duration_ms=round((time.monotonic() - started_at) * 1000),
        )
