"""Adding a property or a unit from the UI (docs/BACKEND.md section 4.8).

A new unit is charged the annual fees that are still ahead: for each fee year the registry
charges, it gets a fee with that year's usual amount and due date, unless that due date has
already passed. A unit registered today does not owe fees that were due before it existed here.
"""
import re
from collections import namedtuple

from django.db import IntegrityError, transaction
from django.db.models import Count

from registry.exceptions import RecordNotFound, ServiceValidationError
from registry.logs import log_event
from registry.models import Fee, FeeBalance, Property, Unit
from registry.services.balances import current_date
from registry.services.importing import MAX_ADDRESS_LENGTH, MAX_LABEL_LENGTH
from registry.services.parsing import parse_text

PROPERTY_CODE_PATTERN = re.compile(r"^P(\d+)$")
MAX_CREATE_ATTEMPTS = 3

FeeTemplate = namedtuple("FeeTemplate", "year amount due_date")


def current_fee_schedule():
    """The usual fee of each year: the amount and due date shared by the most fees of that year."""
    usage = (
        Fee.objects.values("year", "amount", "due_date")
        .annotate(times_used=Count("id"))
        .order_by("year", "-times_used", "-due_date")
    )
    schedule = {}
    for row in usage:
        # Rows are ordered most used first, so the first row of a year is its usual fee.
        schedule.setdefault(row["year"], FeeTemplate(row["year"], row["amount"], row["due_date"]))
    return [schedule[year] for year in sorted(schedule)]


def fee_schedule_for_new_unit(today):
    """The fees a new unit is charged: the usual fee of each year whose due date has not passed yet.

    A fee due today is still ahead (it is not overdue until the day after).
    """
    return [template for template in current_fee_schedule() if template.due_date >= today]


def create_fees_for_unit(unit, schedule):
    """Gives a unit one fee (and its balance row, at zero paid) for each year in the schedule."""
    for template in schedule:
        fee = Fee.objects.create(unit=unit, year=template.year, amount=template.amount, due_date=template.due_date)
        FeeBalance.objects.create(fee=fee)
    return len(schedule)


def next_property_code():
    """The next free code in the P1, P2, P3 sequence."""
    numbers = []
    for code in Property.objects.values_list("code", flat=True):
        match = PROPERTY_CODE_PATTERN.match(code)
        if match:
            numbers.append(int(match.group(1)))
    return f"P{max(numbers, default=0) + 1}"


def validate_unit_labels(raw_labels):
    """Checks the list of unit labels. Returns (labels, errors); errors are keyed units or units[0], units[1]..."""
    if not isinstance(raw_labels, list) or not raw_labels:
        return [], {"units": ["Add at least one unit."]}
    labels = []
    errors = {}
    seen = set()
    for index, raw_label in enumerate(raw_labels):
        label, error = parse_text(raw_label, "unit label", MAX_LABEL_LENGTH)
        if not error and label.lower() in seen:
            error = "This unit label is used more than once."
        if error:
            errors[f"units[{index}]"] = [error]
        else:
            seen.add(label.lower())
            labels.append(label)
    return labels, errors


def validate_new_property(data):
    """Checks the address and the unit labels of a new property. Returns (address, labels, errors)."""
    errors = {}
    address, address_error = parse_text(data.get("address"), "address", MAX_ADDRESS_LENGTH)
    if address_error:
        errors["address"] = [address_error]
    elif Property.objects.filter(address__iexact=address).exists():
        errors["address"] = ["A property with this address already exists."]
    labels, unit_errors = validate_unit_labels(data.get("units"))
    errors.update(unit_errors)
    return address, labels, errors


def register_property(data):
    """Creates a property with its units and their fees, all-or-nothing. Returns the new property."""
    # 1. Check the input first, so nothing is written when it is wrong.
    address, labels, errors = validate_new_property(data)
    if errors:
        raise ServiceValidationError(errors)

    # 2. Work out which fees each new unit gets: what the registry charges, minus years already due.
    schedule = fee_schedule_for_new_unit(current_date())

    # 3. Save the property, its units and their fees in one transaction. If another request
    #    took the same code at the same moment, try again with a fresh code.
    for attempt in range(MAX_CREATE_ATTEMPTS):
        try:
            with transaction.atomic():
                registry_property = Property.objects.create(code=next_property_code(), address=address)
                for label in labels:
                    create_fees_for_unit(Unit.objects.create(property=registry_property, label=label), schedule)
            break
        except IntegrityError:
            if Property.objects.filter(address__iexact=address).exists():
                raise ServiceValidationError({"address": ["A property with this address already exists."]})
            if attempt == MAX_CREATE_ATTEMPTS - 1:
                raise

    log_event(
        "registry", "property_added",
        property_id=registry_property.id, code=registry_property.code, units=len(labels), fees=len(labels) * len(schedule),
    )
    return registry_property


def add_unit(property_id, data):
    """Adds one unit, with its fees, to an existing property. Returns (unit, number_of_fees_created)."""
    try:
        registry_property = Property.objects.get(pk=property_id)
    except Property.DoesNotExist:
        raise RecordNotFound(f"Property {property_id} does not exist.")

    label, error = parse_text(data.get("label"), "unit label", MAX_LABEL_LENGTH)
    if error:
        raise ServiceValidationError({"label": [error]})
    already_used = {"label": [f"Unit {label} already exists in this property."]}
    if Unit.objects.filter(property=registry_property, label__iexact=label).exists():
        raise ServiceValidationError(already_used)

    schedule = fee_schedule_for_new_unit(current_date())
    try:
        with transaction.atomic():
            unit = Unit.objects.create(property=registry_property, label=label)
            fees_created = create_fees_for_unit(unit, schedule)
    except IntegrityError:
        raise ServiceValidationError(already_used)

    log_event("registry", "unit_added", property_id=registry_property.id, unit_id=unit.id, fees=fees_created)
    return unit, fees_created
