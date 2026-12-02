"""Balance, status and property totals (docs/BACKEND.md sections 4.1, 4.2 and 4.7).

This is the only place that decides what "today" is and when a fee is overdue.
"""
import logging
from collections import namedtuple
from datetime import date
from decimal import Decimal

from django.conf import settings
from django.db import models, transaction
from django.db.models import Count, ExpressionWrapper, F, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.utils import timezone

from registry.logs import log_event
from registry.models import Fee, FeeBalance, Property

ZERO = Decimal("0.00")
MONEY_FIELD = models.DecimalField(max_digits=12, decimal_places=2)

FeeTotals = namedtuple("FeeTotals", "amount_paid balance status")
BalanceDrift = namedtuple("BalanceDrift", "fee recorded_amount ledger_amount")


class FeeStatus(models.TextChoices):
    """The four statuses a fee can have. Never stored: overdue changes with the date."""

    PAID = "paid", "Paid"
    PARTLY_PAID = "partly_paid", "Partly paid"
    UNPAID = "unpaid", "Unpaid"
    OVERDUE = "overdue", "Overdue"


def current_date():
    """Returns today's date in the office time zone, or the fixed REGISTRY_TODAY when set.

    Nothing else in the app may call date.today() or datetime.now(): every date
    comparison goes through here so "overdue" flips at the office's local midnight.
    """
    if settings.REGISTRY_TODAY:
        return date.fromisoformat(settings.REGISTRY_TODAY)
    return timezone.localdate()


def calculate_balance(fee_amount, amount_paid):
    """What is still owed on a fee."""
    return fee_amount - amount_paid


def calculate_status(fee_amount, amount_paid, due_date, today):
    """Works out a fee's status. Overdue wins over partly paid and unpaid."""
    balance = calculate_balance(fee_amount, amount_paid)
    if balance <= 0:
        return FeeStatus.PAID
    if due_date < today:
        # Past due and not fully paid. A fee is not overdue on its due date itself.
        return FeeStatus.OVERDUE
    if amount_paid > 0:
        return FeeStatus.PARTLY_PAID
    return FeeStatus.UNPAID


def describe_fee_totals(fee_amount, amount_paid, due_date, today):
    """Returns amount paid, balance and status for one fee."""
    return FeeTotals(
        amount_paid=amount_paid,
        balance=calculate_balance(fee_amount, amount_paid),
        status=calculate_status(fee_amount, amount_paid, due_date, today),
    )


UnitSummary = namedtuple("UnitSummary", "outstanding_balance status")


def combine_status(outstanding_balance, amount_paid, has_overdue):
    """One of the four statuses for a group of fees (a unit or a property), from its totals.

    Overdue wins. Then paid when nothing is owed, partly paid when something has been paid and
    something is still owed, and unpaid when nothing has been paid yet.
    """
    if has_overdue:
        return FeeStatus.OVERDUE
    if outstanding_balance <= 0:
        return FeeStatus.PAID
    if amount_paid > 0:
        return FeeStatus.PARTLY_PAID
    return FeeStatus.UNPAID


def summarize_unit(fee_totals):
    """Sums up a unit from the totals of its fees: what is owed in all, and one of the four statuses.

    A unit with no fees has no status (None).
    """
    if not fee_totals:
        return UnitSummary(ZERO, None)
    outstanding_balance = sum((totals.balance for totals in fee_totals), ZERO)
    amount_paid = sum((totals.amount_paid for totals in fee_totals), ZERO)
    has_overdue = any(totals.status == FeeStatus.OVERDUE for totals in fee_totals)
    return UnitSummary(outstanding_balance, combine_status(outstanding_balance, amount_paid, has_overdue))


def property_status(outstanding_balance, overdue_balance, amount_paid_total, fee_count):
    """One of the four statuses for a whole property, from its totals. None when it has no fees."""
    if fee_count == 0:
        return None
    return combine_status(outstanding_balance, amount_paid_total, overdue_balance > 0)


def overdue_condition(path_to_fee, today):
    """The one definition of an overdue fee, as a query condition.

    `path_to_fee` is where the fee sits relative to the model being queried,
    for example "" when querying fees or "units__fees__" when querying properties.
    """
    return Q(**{
        f"{path_to_fee}due_date__lt": today,
        f"{path_to_fee}balance__amount_paid__lt": F(f"{path_to_fee}amount"),
    })


def annotate_property_totals(properties, today):
    """Adds unit_count, outstanding_balance and overdue_balance to a properties queryset.

    One query over fees and their balance rows. The payments table is not touched,
    and fee and balance are one-to-one, so no rows are repeated and the sums are right.
    """
    fee_balance = ExpressionWrapper(
        F("units__fees__amount") - F("units__fees__balance__amount_paid"),
        output_field=MONEY_FIELD,
    )
    return properties.annotate(
        unit_count=Count("units", distinct=True),
        fee_count=Count("units__fees", distinct=True),
        amount_paid_total=Coalesce(Sum("units__fees__balance__amount_paid"), Value(ZERO), output_field=MONEY_FIELD),
        outstanding_balance=Coalesce(Sum(fee_balance), Value(ZERO), output_field=MONEY_FIELD),
        overdue_balance=Coalesce(
            Sum(fee_balance, filter=overdue_condition("units__fees__", today)),
            Value(ZERO),
            output_field=MONEY_FIELD,
        ),
    )


def list_properties_with_totals(today, search=None):
    """Properties with their totals, optionally filtered by address (case-insensitive)."""
    properties = Property.objects.all()
    if search:
        properties = properties.filter(address__icontains=search)
    return annotate_property_totals(properties, today)


def fees_with_ledger_totals():
    """Every fee with the sum of its payments, calculated from the ledger."""
    return Fee.objects.select_related("unit__property").annotate(
        ledger_total=Coalesce(Sum("payments__amount"), Value(ZERO), output_field=MONEY_FIELD)
    )


def rebuild_balances(dry_run=False):
    """Recalculates every fee balance from the payments ledger and reports differences.

    Returns (fees_checked, drifts). With dry_run nothing is changed.
    """
    drifts = []
    fees_checked = 0
    with transaction.atomic():
        for fee in fees_with_ledger_totals():
            fees_checked += 1
            balance = FeeBalance.objects.select_for_update().filter(fee=fee).first()
            recorded_amount = balance.amount_paid if balance else None
            if recorded_amount == fee.ledger_total:
                continue
            drifts.append(BalanceDrift(fee, recorded_amount, fee.ledger_total))
            if not dry_run:
                FeeBalance.objects.update_or_create(fee=fee, defaults={"amount_paid": fee.ledger_total})
    log_balance_result(fees_checked, drifts, dry_run)
    return fees_checked, drifts


def log_balance_result(fees_checked, drifts, dry_run):
    """Writes the balance log line: drift_found when something differs, rebuilt otherwise."""
    if drifts:
        log_event(
            "balance", "drift_found", logging.WARNING,
            fees_checked=fees_checked, drift_count=len(drifts), dry_run=dry_run,
        )
    else:
        log_event("balance", "rebuilt", fees_checked=fees_checked, drift_count=0, dry_run=dry_run)
