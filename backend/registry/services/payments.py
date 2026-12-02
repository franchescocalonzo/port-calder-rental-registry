"""Recording payments (docs/BACKEND.md section 4.3).

The rules live here, not in views or serializers, so a manual payment and a
payment from an imported file are checked in exactly the same way.
"""
import logging
from collections import namedtuple

from django.db import transaction

from registry.exceptions import RecordNotFound, ServiceValidationError
from registry.logs import log_event
from registry.models import FeeBalance, Payment
from registry.services.balances import current_date, describe_fee_totals
from registry.services.parsing import is_blank, parse_amount, parse_iso_date

MAX_REFERENCE_LENGTH = 50

RecordedPayment = namedtuple("RecordedPayment", "payment totals")


def parse_date_received(value, today):
    """Parses the date received and refuses a date after today (office time)."""
    if is_blank(value):
        return None, "Enter the date the payment was received."
    received_on, error = parse_iso_date(value)
    if error:
        return None, error
    if received_on > today:
        return None, "The date received cannot be in the future."
    return received_on, None


def parse_method(value):
    """Checks the payment method is one of check, cash or card."""
    if is_blank(value):
        return None, "Select a payment method."
    if not isinstance(value, str) or value.strip() not in Payment.Method.values:
        return None, "Choose check, cash or card."
    return value.strip(), None


def parse_reference(value):
    """Trims the optional reference. Empty is fine; it can't be longer than the limit."""
    if value is None:
        return "", None
    if not isinstance(value, str):
        return None, "Reference must be text."
    reference = value.strip()
    if len(reference) > MAX_REFERENCE_LENGTH:
        return None, f"Reference can be at most {MAX_REFERENCE_LENGTH} characters."
    return reference, None


def validate_payment_fields(data, today):
    """Checks the format of the payment fields. Returns (clean_values, errors_by_field).

    Every field is checked, so the user sees all problems at once.
    """
    parsers = {
        "amount": lambda: parse_amount(data.get("amount")),
        "received_on": lambda: parse_date_received(data.get("received_on"), today),
        "method": lambda: parse_method(data.get("method")),
        "reference": lambda: parse_reference(data.get("reference")),
    }
    clean_values = {}
    errors = {}
    for field_name, parse in parsers.items():
        value, error = parse()
        if error:
            errors[field_name] = [error]
        else:
            clean_values[field_name] = value
    return clean_values, errors


def describe_overpayment(amount, fee_amount, amount_paid):
    """Returns the error message when the payment is bigger than what is still owed."""
    remaining = fee_amount - amount_paid
    if amount > remaining:
        return f"Payment of {amount} is more than the remaining balance of {remaining}."
    return None


def lock_fee_balance(fee_id):
    """Loads the fee's balance row and locks it until the transaction ends.

    The lock makes two staff members paying the same fee wait for each other, so
    they can't both pass the overpayment check and overpay together.
    """
    try:
        return FeeBalance.objects.select_for_update(of=("self",)).select_related("fee").get(fee_id=fee_id)
    except FeeBalance.DoesNotExist:
        raise RecordNotFound(f"Fee {fee_id} does not exist.")


def payment_already_recorded(fee, clean_values):
    """True when the same fee already has a payment with the same amount, date, method and reference."""
    return Payment.objects.filter(
        fee=fee,
        amount=clean_values["amount"],
        received_on=clean_values["received_on"],
        method=clean_values["method"],
        reference=clean_values["reference"],
    ).exists()


def add_payment_to_balance(fee_balance, clean_values, user):
    """Saves the payment and adds it to the fee's running total. Call it inside a transaction."""
    payment = Payment.objects.create(
        fee=fee_balance.fee,
        amount=clean_values["amount"],
        received_on=clean_values["received_on"],
        method=clean_values["method"],
        reference=clean_values["reference"],
        created_by=user,
    )
    fee_balance.amount_paid += clean_values["amount"]
    fee_balance.save(update_fields=["amount_paid", "updated_at"])
    return payment


def reject_payment(fee_id, data, errors):
    """Logs a rejected payment (which fields failed) and raises the validation error."""
    log_event(
        "payment", "rejected", logging.WARNING,
        fee_id=fee_id, amount=data.get("amount"), reason=",".join(errors),
    )
    raise ServiceValidationError(errors)


def record_payment(fee_id, data, user):
    """Records a payment on a fee and updates its running balance in one transaction.

    Returns the saved payment and the fee's new totals. Raises ServiceValidationError
    for bad input and RecordNotFound when the fee does not exist.
    """
    today = current_date()

    # 1. Check the format first. Nothing touches the database if the input is wrong.
    clean_values, errors = validate_payment_fields(data, today)
    if errors:
        reject_payment(fee_id, data, errors)

    with transaction.atomic():
        # 2. Lock the fee's balance, so the check below stays true until we save.
        fee_balance = lock_fee_balance(fee_id)

        # 3. Refuse a payment bigger than what is still owed, so balances never go negative.
        message = describe_overpayment(clean_values["amount"], fee_balance.fee.amount, fee_balance.amount_paid)
        if message:
            reject_payment(fee_id, data, {"amount": [message]})

        # 4. Save the payment and update the running balance together, so they never disagree.
        payment = add_payment_to_balance(fee_balance, clean_values, user)

    totals = describe_fee_totals(fee_balance.fee.amount, fee_balance.amount_paid, fee_balance.fee.due_date, today)
    log_event(
        "payment", "recorded",
        fee_id=fee_id, amount=payment.amount, method=payment.method, balance=totals.balance,
    )
    return RecordedPayment(payment, totals)
