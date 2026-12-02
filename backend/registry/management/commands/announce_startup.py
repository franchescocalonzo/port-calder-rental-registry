"""Writes a startup log line, so the entrypoint steps show up in the same format as every other log."""
import logging

from django.conf import settings
from django.core.management.base import BaseCommand

from registry.logs import log_event

STARTUP_EVENTS = ("check_passed", "check_failed", "migrated")


class Command(BaseCommand):
    """Logs one startup event with the office time zone in use, so support can see it."""

    help = "Writes a startup log line (check_passed, check_failed or migrated)."
    # It must still run after a failed check, to be able to log that the check failed.
    requires_system_checks = []

    def add_arguments(self, parser):
        """--event says which step just finished."""
        parser.add_argument("--event", required=True, choices=STARTUP_EVENTS)

    def handle(self, *args, **options):
        """Writes the line. A failed check is logged as an error."""
        event = options["event"]
        level = logging.ERROR if event == "check_failed" else logging.INFO
        log_event("startup", event, level, time_zone=settings.REGISTRY_TIME_ZONE)
