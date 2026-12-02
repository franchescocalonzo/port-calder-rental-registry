"""One-line key=value logging, so support and developers read every log the same way.

Every line starts with the same base fields (time, level, process, event,
request_id, user), followed by the extra fields of that process.
See docs/BACKEND.md section 6.2 for the full list of processes and events.
"""
import logging
from contextvars import ContextVar
from datetime import datetime, timezone

# Which part of the app wrote the line. A fixed list keeps the logs easy to search.
PROCESSES = frozenset(
    {"startup", "request", "auth", "payment", "import", "registry", "balance", "health", "error"}
)
# Lines written by libraries (Django, gunicorn) get this process name.
LIBRARY_PROCESS = "system"

NO_VALUE = "-"
BASE_FIELD_NAMES = ("time", "level", "process", "event", "request_id", "user")

# Set by the request middleware (and the authentication class), so every log line
# written while a request is handled carries the same request id and user.
current_request_id = ContextVar("current_request_id", default=NO_VALUE)
current_username = ContextVar("current_username", default=NO_VALUE)

logger = logging.getLogger("registry")


def format_log_value(value):
    """Turns a value into log text, quoting it when it holds spaces, quotes or '='."""
    if value is None:
        return NO_VALUE
    text = str(value)
    needs_quotes = text == "" or any(character in text for character in ' "=\\\n\r\t')
    if not needs_quotes:
        return text
    escaped = (
        text.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("\t", "\\t")
    )
    return f'"{escaped}"'


def log_event(process, event, level=logging.INFO, exc_info=None, **fields):
    """Writes one structured log line. This is the only way application code should log."""
    if process not in PROCESSES:
        raise ValueError(f"Unknown log process '{process}'. Use one of: {sorted(PROCESSES)}")
    clashing_names = set(fields) & set(BASE_FIELD_NAMES)
    if clashing_names:
        raise ValueError(f"Log fields {sorted(clashing_names)} are reserved base fields")
    logger.log(
        level,
        event,
        exc_info=exc_info,
        extra={"log_process": process, "log_event": event, "log_fields": fields},
    )


class KeyValueFormatter(logging.Formatter):
    """Formats a log record as one `key=value` line."""

    def format(self, record):
        """Builds the line: base fields first, then the extra fields of the process."""
        fields = {**self.build_base_fields(record), **self.build_extra_fields(record)}
        line = " ".join(f"{key}={format_log_value(value)}" for key, value in fields.items())
        if record.exc_info:
            # Python's normal traceback follows the line, as docs/BACKEND.md 6.2 describes.
            line += "\n" + self.formatException(record.exc_info)
        return line

    def build_base_fields(self, record):
        """Returns the fields that every line has, in a fixed order."""
        logged_at = datetime.fromtimestamp(record.created, tz=timezone.utc)
        return {
            "time": logged_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "level": record.levelname,
            "process": getattr(record, "log_process", LIBRARY_PROCESS),
            "event": getattr(record, "log_event", record.name),
            "request_id": current_request_id.get(),
            "user": current_username.get(),
        }

    def build_extra_fields(self, record):
        """Returns the process-specific fields, or the message for library lines."""
        if hasattr(record, "log_fields"):
            return record.log_fields
        return {"message": record.getMessage()}
