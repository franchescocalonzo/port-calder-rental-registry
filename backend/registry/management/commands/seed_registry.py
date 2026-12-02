"""Loads the seed file (seed/registry.json) into the database."""
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from registry.exceptions import PayloadTooLarge, ServiceValidationError
from registry.logs import log_event
from registry.services.importing import import_registry, parse_registry_json


def describe_problems(problem):
    """Turns a validation error into readable lines, one per problem."""
    lines = [problem.message]
    for location, messages in problem.fields.items():
        lines.extend(f"  {location}: {message}" for message in messages)
    return "\n".join(lines)


class Command(BaseCommand):
    """Imports the seed file. Safe to run again: nothing is duplicated."""

    help = "Loads the seed registry file. Running it again creates nothing new."

    def add_arguments(self, parser):
        """Lets a different file be given, for example when the seed is mounted elsewhere."""
        parser.add_argument("--file", default=settings.SEED_FILE_PATH, help="Path to the registry JSON file.")

    def handle(self, *args, **options):
        """Reads the file, imports it all-or-nothing, and prints the summary."""
        path = Path(options["file"])
        if not path.is_file():
            raise CommandError(f"Seed file not found: {path}")
        try:
            counts = import_registry(parse_registry_json(path.read_bytes()), user=None, source="seed")
        except ServiceValidationError as problem:
            raise CommandError(describe_problems(problem))
        except PayloadTooLarge:
            raise CommandError("The seed file is larger than 1 MB.")
        log_event("startup", "seeded", step="seed_registry", **counts)
        self.stdout.write(self.style.SUCCESS("Seed loaded: " + ", ".join(f"{key}={value}" for key, value in counts.items())))
