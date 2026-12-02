"""Creates the demo staff users, so different users can be shown using the same endpoints."""
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from registry.logs import log_event

DEMO_USERNAMES = ("staff1", "staff2")


class Command(BaseCommand):
    """Creates staff1 and staff2 when they do not exist. Existing users are left as they are."""

    help = "Creates the demo staff users using DEMO_STAFF_PASSWORD. Does nothing when it is not set."

    def handle(self, *args, **options):
        """Creates any missing demo user, or skips everything when no password is configured."""
        # 1. No password means no demo users, so a real deployment never gets a guessable account.
        if not settings.DEMO_STAFF_PASSWORD:
            self.stdout.write("DEMO_STAFF_PASSWORD is not set: no demo users created.")
            log_event("startup", "seeded", step="seed_demo_users", created=0, reason="no_password")
            return
        # 2. Create the users that are missing. Existing users keep their current password.
        created = [username for username in DEMO_USERNAMES if self.create_user_if_missing(username)]
        log_event("startup", "seeded", step="seed_demo_users", created=len(created))
        self.stdout.write(self.style.SUCCESS(f"Demo users created: {', '.join(created) or 'none (already exist)'}"))

    def create_user_if_missing(self, username):
        """Creates one demo user. Returns True when it was created."""
        user_model = get_user_model()
        if user_model.objects.filter(username=username).exists():
            return False
        user_model.objects.create_user(username=username, password=settings.DEMO_STAFF_PASSWORD)
        return True
