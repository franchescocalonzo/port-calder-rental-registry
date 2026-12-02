"""Small helpers that turn untrusted input values into clean Python values.

Each helper returns (value, error_message). The error message is None when the
value is fine, so callers can collect every problem instead of stopping at the first.
"""
import re
from datetime import date
from decimal import Decimal, InvalidOperation

MAX_DECIMAL_PLACES = 2
TWO_PLACES = Decimal("0.01")
# The largest amount a money column (10 digits, 2 decimals) can hold.
MAX_AMOUNT = Decimal("99999999.99")
ISO_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def is_blank(value):
    """True for a missing value or text that is empty after trimming."""
    return value is None or (isinstance(value, str) and not value.strip())


def parse_amount(value):
    """Parses a money amount: a positive number with at most 2 decimal places."""
    if is_blank(value):
        return None, "Enter the amount."
    if isinstance(value, bool):
        return None, "Enter a valid amount, for example 250.00."
    try:
        # Decimal, never float, so 30.04 + 70.07 + 149.89 is exactly 250.00.
        amount = Decimal(str(value).strip())
    except InvalidOperation:
        return None, "Enter a valid amount, for example 250.00."
    if not amount.is_finite():
        return None, "Enter a valid amount, for example 250.00."
    if amount <= 0:
        return None, "Amount must be greater than zero."
    if amount.as_tuple().exponent < -MAX_DECIMAL_PLACES:
        return None, "Amount can have at most 2 decimal places."
    if amount > MAX_AMOUNT:
        return None, "Amount is too large."
    return amount.quantize(TWO_PLACES), None


def parse_iso_date(value):
    """Parses a calendar date written exactly as YYYY-MM-DD."""
    if is_blank(value):
        return None, "Enter a date."
    if not isinstance(value, str) or not ISO_DATE_PATTERN.match(value.strip()):
        return None, "Enter a valid date (YYYY-MM-DD)."
    try:
        return date.fromisoformat(value.strip()), None
    except ValueError:
        return None, "Enter a valid date (YYYY-MM-DD)."


def parse_text(value, label, max_length):
    """Parses required text, trimmed, with a length limit."""
    if is_blank(value):
        return None, f"Enter the {label}."
    if not isinstance(value, str):
        return None, f"The {label} must be text."
    text = value.strip()
    if len(text) > max_length:
        return None, f"The {label} can be at most {max_length} characters."
    return text, None


def parse_year(value):
    """Parses a fee year such as 2026."""
    if isinstance(value, bool) or not isinstance(value, int):
        return None, "Enter the year as a whole number, for example 2026."
    if not 1900 <= value <= 2200:
        return None, "Enter a year between 1900 and 2200."
    return value, None
