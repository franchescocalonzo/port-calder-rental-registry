"""Shared helpers for the tests.

Tests pin "today" to the seed export date, so results never change as the calendar moves.
Run them with DJANGO_DEBUG=true (the production HTTPS redirect would break the test client).
"""
import io
import itertools
import json
import logging
from contextlib import contextmanager
from datetime import date
from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from registry.logs import KeyValueFormatter
from registry.models import Fee, FeeBalance, Property, Unit
from registry.services.balances import fees_with_ledger_totals
from registry.services.importing import import_registry

SEED_TODAY = "2026-11-20"
DEMO_PASSWORD = "demo-pass-123"
VALID_PAYMENT = {"amount": "50.00", "received_on": "2026-11-01", "method": "check", "reference": "1050"}

_property_numbers = itertools.count(1)


def read_seed_data():
    """Reads seed/registry.json as Python data."""
    with open(settings.SEED_FILE_PATH, encoding="utf-8") as seed_file:
        return json.load(seed_file)


def load_seed():
    """Loads the seed file the same way the startup command does."""
    return import_registry(read_seed_data(), user=None, source="seed")


def make_user(username="tester"):
    """Creates a staff user."""
    return get_user_model().objects.create_user(username=username, password=DEMO_PASSWORD)


def make_fee(amount="250.00", due_date=date(2026, 7, 1), year=2026):
    """Creates a property, a unit, a fee and its balance row. Returns the fee."""
    number = next(_property_numbers)
    registry_property = Property.objects.create(code=f"T{number}", address=f"{number} Test Street")
    unit = Unit.objects.create(property=registry_property, label="1")
    fee = Fee.objects.create(unit=unit, year=year, amount=Decimal(amount), due_date=due_date)
    FeeBalance.objects.create(fee=fee)
    return fee


def client_for(user):
    """An API client signed in as the user."""
    token, _created = Token.objects.get_or_create(user=user)
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
    return client


def ledger_matches_balance_table():
    """True when every fee's balance row equals the sum of its payments."""
    return all(
        fee.balance.amount_paid == fee.ledger_total
        for fee in fees_with_ledger_totals().select_related("balance")
    )


@contextmanager
def capture_logs():
    """Collects what the app logs, in the real key=value format. Yields a function returning the text so far."""
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(KeyValueFormatter())
    logger = logging.getLogger("registry")
    logger.addHandler(handler)
    try:
        yield stream.getvalue
    finally:
        logger.removeHandler(handler)
