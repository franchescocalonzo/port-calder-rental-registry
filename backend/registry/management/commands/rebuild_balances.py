"""Recalculates every fee balance from the payments ledger."""
from django.core.management.base import BaseCommand

from registry.services.balances import rebuild_balances


class Command(BaseCommand):
    """Repairs the balance table if it ever disagrees with the payments ledger."""

    help = "Recalculates fee balances from the payments ledger and reports any difference."

    def add_arguments(self, parser):
        """--dry-run reports differences without changing anything."""
        parser.add_argument("--dry-run", action="store_true", help="Only report differences.")

    def handle(self, *args, **options):
        """Runs the rebuild and prints what it found."""
        fees_checked, drifts = rebuild_balances(dry_run=options["dry_run"])
        for drift in drifts:
            self.stdout.write(
                f"{drift.fee}: balance table says {drift.recorded_amount}, ledger says {drift.ledger_amount}"
            )
        verb = "found" if options["dry_run"] else "fixed"
        self.stdout.write(self.style.SUCCESS(f"Checked {fees_checked} fees, {verb} {len(drifts)} differences."))
