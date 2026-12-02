"""Waits until the database accepts connections (used by the Docker entrypoint)."""
import time

from django.core.management.base import BaseCommand, CommandError
from django.db import OperationalError, connection


class Command(BaseCommand):
    """Retries the database connection once a second until it works or the time runs out."""

    help = "Waits until the database accepts connections."

    def add_arguments(self, parser):
        """--timeout is how many seconds to keep trying."""
        parser.add_argument("--timeout", type=int, default=60, help="Seconds to wait before giving up.")

    def handle(self, *args, **options):
        """Tries to connect until it works. Fails clearly when the time runs out."""
        deadline = time.monotonic() + options["timeout"]
        while True:
            try:
                connection.ensure_connection()
                self.stdout.write(self.style.SUCCESS("Database is ready."))
                return
            except OperationalError:
                connection.close()
                if time.monotonic() >= deadline:
                    raise CommandError(f"The database did not answer within {options['timeout']} seconds.")
                time.sleep(1)
