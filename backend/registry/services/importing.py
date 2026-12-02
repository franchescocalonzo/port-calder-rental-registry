"""Registry import (docs/BACKEND.md section 4.4).

One service loads a registry file in the format of seed/registry.json. It is used
by the startup seed command and by the manual upload, so the rules live in one place.
The import is all-or-nothing: if anything is wrong, nothing is saved.
"""
import json
import logging

from django.db import transaction

from registry.exceptions import PayloadTooLarge, ServiceValidationError
from registry.logs import log_event
from registry.models import Fee, FeeBalance, Property, Unit
from registry.services.balances import current_date
from registry.services.parsing import parse_amount, parse_iso_date, parse_text, parse_year
from registry.services.payments import (
    add_payment_to_balance,
    describe_overpayment,
    payment_already_recorded,
    validate_payment_fields,
)

MAX_UPLOAD_BYTES = 1024 * 1024
MAX_CODE_LENGTH = 20
MAX_ADDRESS_LENGTH = 200
MAX_LABEL_LENGTH = 20


def add_error(errors, location, message):
    """Records a problem under its location, for example payments[3].amount."""
    errors.setdefault(location, []).append(message)


def new_counts():
    """The summary every import returns."""
    return {
        "properties_created": 0,
        "units_created": 0,
        "fees_created": 0,
        "payments_created": 0,
        "payments_skipped": 0,
    }


# --- Reading the file ----------------------------------------------------------


def parse_registry_json(raw_bytes):
    """Turns the raw bytes of an uploaded or seed file into data, or raises a clear error."""
    if len(raw_bytes) > MAX_UPLOAD_BYTES:
        raise PayloadTooLarge()
    try:
        return json.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise ServiceValidationError({"file": ["The file is not valid JSON."]}, "The file could not be read.")


# --- Step 1: check the format of the whole file --------------------------------


def validate_fee(item, location, errors):
    """Checks one fee entry of a unit."""
    if not isinstance(item, dict):
        add_error(errors, location, "Each fee must be an object.")
        return None
    year, year_error = parse_year(item.get("year"))
    amount, amount_error = parse_amount(item.get("amount"))
    due_date, due_date_error = parse_iso_date(item.get("due_date"))
    for field_name, error in (("year", year_error), ("amount", amount_error), ("due_date", due_date_error)):
        if error:
            add_error(errors, f"{location}.{field_name}", error)
    return {"location": location, "year": year, "amount": amount, "due_date": due_date}


def validate_unit(item, location, errors):
    """Checks one unit entry and its fees."""
    if not isinstance(item, dict):
        add_error(errors, location, "Each unit must be an object.")
        return None
    label, label_error = parse_text(item.get("label"), "unit label", MAX_LABEL_LENGTH)
    if label_error:
        add_error(errors, f"{location}.label", label_error)
    raw_fees = item.get("fees", [])
    if not isinstance(raw_fees, list):
        add_error(errors, f"{location}.fees", "Fees must be a list.")
        raw_fees = []
    fees = [validate_fee(fee, f"{location}.fees[{index}]", errors) for index, fee in enumerate(raw_fees)]
    return {"location": location, "label": label, "fees": fees}


def validate_property(item, location, errors):
    """Checks one property entry and its units."""
    if not isinstance(item, dict):
        add_error(errors, location, "Each property must be an object.")
        return None
    code, code_error = parse_text(item.get("id"), "property id", MAX_CODE_LENGTH)
    address, address_error = parse_text(item.get("address"), "address", MAX_ADDRESS_LENGTH)
    for field_name, error in (("id", code_error), ("address", address_error)):
        if error:
            add_error(errors, f"{location}.{field_name}", error)
    raw_units = item.get("units")
    if not isinstance(raw_units, list) or not raw_units:
        add_error(errors, f"{location}.units", "A property needs at least one unit.")
        raw_units = []
    units = [validate_unit(unit, f"{location}.units[{index}]", errors) for index, unit in enumerate(raw_units)]
    return {"location": location, "code": code, "address": address, "units": units}


def validate_payment_entry(item, location, today, errors):
    """Checks one payment entry: which fee it belongs to, then the payment fields."""
    if not isinstance(item, dict):
        add_error(errors, location, "Each payment must be an object.")
        return None
    property_code, code_error = parse_text(item.get("property"), "property id", MAX_CODE_LENGTH)
    unit_label, label_error = parse_text(item.get("unit"), "unit label", MAX_LABEL_LENGTH)
    year, year_error = parse_year(item.get("year"))
    for field_name, error in (("property", code_error), ("unit", label_error), ("year", year_error)):
        if error:
            add_error(errors, f"{location}.{field_name}", error)
    clean_values, field_errors = validate_payment_fields(item, today)
    for field_name, messages in field_errors.items():
        for message in messages:
            add_error(errors, f"{location}.{field_name}", message)
    return {
        "location": location,
        "property_code": property_code,
        "unit_label": unit_label,
        "year": year,
        **clean_values,
    }


def validate_registry_file(data, today):
    """Checks the format of the whole file. Returns (clean_file, errors_by_location)."""
    errors = {}
    if not isinstance(data, dict):
        return None, {"file": ["The file must contain a JSON object."]}
    if data.get("exported_on") is not None:
        _, exported_on_error = parse_iso_date(data["exported_on"])
        if exported_on_error:
            add_error(errors, "exported_on", exported_on_error)
    raw_properties = data.get("properties")
    if not isinstance(raw_properties, list):
        add_error(errors, "properties", "The file needs a list called properties.")
        raw_properties = []
    raw_payments = data.get("payments", [])
    if not isinstance(raw_payments, list):
        add_error(errors, "payments", "Payments must be a list.")
        raw_payments = []
    clean_file = {
        "properties": [validate_property(item, f"properties[{i}]", errors) for i, item in enumerate(raw_properties)],
        "payments": [validate_payment_entry(item, f"payments[{i}]", today, errors) for i, item in enumerate(raw_payments)],
    }
    return clean_file, errors


# --- Step 2: write everything in one transaction -------------------------------


def get_or_create_property(item, counts, errors):
    """Finds the property by code or creates it. Never changes an existing property."""
    existing = Property.objects.filter(code=item["code"]).first()
    if existing:
        if existing.address != item["address"]:
            add_error(errors, f"{item['location']}.address", f"Property {item['code']} already exists with a different address.")
            return None
        return existing
    if Property.objects.filter(address=item["address"]).exists():
        add_error(errors, f"{item['location']}.address", "Another property already uses this address.")
        return None
    counts["properties_created"] += 1
    return Property.objects.create(code=item["code"], address=item["address"])


def get_or_create_unit(registry_property, item, counts):
    """Finds the unit by label inside its property or creates it."""
    unit, created = Unit.objects.get_or_create(property=registry_property, label=item["label"])
    if created:
        counts["units_created"] += 1
    return unit


def import_fee(unit, item, counts, errors):
    """Creates the fee and its balance row. An existing fee must match exactly; it is never overwritten."""
    existing = Fee.objects.filter(unit=unit, year=item["year"]).first()
    if existing:
        if existing.amount != item["amount"] or existing.due_date != item["due_date"]:
            add_error(errors, item["location"], f"Fee for {item['year']} already exists with a different amount or due date.")
        # Repair a missing balance row, so every fee always has one.
        FeeBalance.objects.get_or_create(fee=existing)
        return
    fee = Fee.objects.create(unit=unit, year=item["year"], amount=item["amount"], due_date=item["due_date"])
    FeeBalance.objects.create(fee=fee)
    counts["fees_created"] += 1


def import_property(item, counts, errors):
    """Imports one property with its units and fees."""
    registry_property = get_or_create_property(item, counts, errors)
    if registry_property is None:
        return
    for unit_item in item["units"]:
        unit = get_or_create_unit(registry_property, unit_item, counts)
        for fee_item in unit_item["fees"]:
            import_fee(unit, fee_item, counts, errors)


def find_locked_balance(item):
    """Finds the balance row of the fee a payment names, and locks it. None if there is no such fee."""
    return (
        FeeBalance.objects.select_for_update(of=("self",))
        .select_related("fee")
        .filter(
            fee__unit__property__code=item["property_code"],
            fee__unit__label=item["unit_label"],
            fee__year=item["year"],
        )
        .first()
    )


def import_payment(item, user, counts, errors):
    """Imports one payment with the same rules as a manually entered payment."""
    # 1. Find the fee the payment names and lock its balance.
    fee_balance = find_locked_balance(item)
    if fee_balance is None:
        add_error(
            errors, item["location"],
            f"No fee found for property {item['property_code']}, unit {item['unit_label']}, year {item['year']}.",
        )
        return
    # 2. Skip a payment that is already recorded, so uploading the same file twice is safe.
    if payment_already_recorded(fee_balance.fee, item):
        counts["payments_skipped"] += 1
        return
    # 3. Refuse a payment bigger than what is still owed.
    message = describe_overpayment(item["amount"], fee_balance.fee.amount, fee_balance.amount_paid)
    if message:
        add_error(errors, f"{item['location']}.amount", message)
        return
    # 4. Save the payment and update the running balance together.
    add_payment_to_balance(fee_balance, item, user)
    counts["payments_created"] += 1


def write_registry(clean_file, user):
    """Writes properties first, then payments. Returns (counts, errors). Call inside a transaction."""
    counts = new_counts()
    errors = {}
    for property_item in clean_file["properties"]:
        import_property(property_item, counts, errors)
    for payment_item in clean_file["payments"]:
        import_payment(payment_item, user, counts, errors)
    return counts, errors


# --- The import ------------------------------------------------------------------


def count_problems(errors):
    """Total number of messages in an errors-by-location dictionary."""
    return sum(len(messages) for messages in errors.values())


def fail_import(errors, source):
    """Logs a failed import and raises the validation error that tells the user why."""
    problems = count_problems(errors)
    log_event("import", "failed", logging.WARNING, source=source, problems=problems)
    noun = "problem" if problems == 1 else "problems"
    raise ServiceValidationError(errors, f"The file has {problems} {noun}. Nothing was imported.")


def import_registry(data, user=None, source="upload"):
    """Imports a registry file all-or-nothing. Returns the summary counts.

    `source` is "seed" or "upload" (used in the logs). `user` is who uploaded the
    file, saved as created_by on the new payments; the startup seed has no user.
    """
    log_event("import", "started", source=source)
    today = current_date()

    # 1. Check the whole file first, so the user gets every format problem in one go.
    clean_file, errors = validate_registry_file(data, today)
    if errors:
        fail_import(errors, source)

    # 2. Write everything inside one transaction. Raising rolls it all back, so a
    #    file with even one bad row leaves the database untouched.
    try:
        with transaction.atomic():
            counts, errors = write_registry(clean_file, user)
            if errors:
                raise ServiceValidationError(errors)
    except ServiceValidationError as problem:
        fail_import(problem.fields, source)

    # 3. Report what happened.
    log_event("import", "finished", source=source, **counts)
    return counts
