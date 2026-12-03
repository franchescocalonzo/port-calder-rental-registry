"""Database models: Property, Unit, Fee, FeeBalance and Payment.

The payments table is the ledger and the source of truth. FeeBalance keeps the
running total of each fee so screens never have to add up the ledger
(docs/BACKEND.md sections 3 and 4.7).
"""
from decimal import Decimal

from django.conf import settings
from django.db import models


class Property(models.Model):
    """A building with an address and one or more units."""

    # Short id from the seed file (for example "P1"), used to match imported payments.
    code = models.CharField(max_length=20, unique=True)
    address = models.CharField(max_length=200, unique=True)

    class Meta:
        db_table = "properties"
        ordering = ["address"]
        verbose_name_plural = "properties"

    def __str__(self):
        return f"{self.address} ({self.code})"


class Unit(models.Model):
    """A rental unit inside a property, identified by a label such as 1A or 101."""

    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name="units")
    label = models.CharField(max_length=20)

    class Meta:
        db_table = "units"
        ordering = ["label"]
        constraints = [
            models.UniqueConstraint(fields=["property", "label"], name="unique_unit_label_per_property"),
        ]

    def __str__(self):
        return f"{self.property.code} / {self.label}"


class Fee(models.Model):
    """The annual registration fee for one unit for one year."""

    unit = models.ForeignKey(Unit, on_delete=models.CASCADE, related_name="fees")
    year = models.PositiveSmallIntegerField()
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    # A plain calendar date. No time zone is involved (docs/BACKEND.md 4.6).
    due_date = models.DateField()

    class Meta:
        db_table = "fees"
        ordering = ["year"]
        constraints = [
            models.UniqueConstraint(fields=["unit", "year"], name="unique_fee_per_unit_and_year"),
            models.CheckConstraint(condition=models.Q(amount__gt=Decimal("0")), name="fee_amount_positive"),
        ]

    def __str__(self):
        return f"{self.unit} / {self.year}"


class FeeBalance(models.Model):
    """Running total of what has been paid on a fee, kept in step with its payments."""

    fee = models.OneToOneField(Fee, on_delete=models.CASCADE, primary_key=True, related_name="balance")
    amount_paid = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "fee_balances"
        constraints = [
            models.CheckConstraint(condition=models.Q(amount_paid__gte=Decimal("0")), name="balance_not_negative"),
        ]

    def __str__(self):
        return f"{self.fee}: paid {self.amount_paid}"


class Payment(models.Model):
    """Money received against one fee. Payments are never edited or deleted."""

    class Method(models.TextChoices):
        CHECK = "check", "Check"
        CASH = "cash", "Cash"
        CARD = "card", "Card"

    # PROTECT: a fee that has payments can't be deleted by accident.
    fee = models.ForeignKey(Fee, on_delete=models.PROTECT, related_name="payments")
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    # The day the money arrived, as a plain calendar date.
    received_on = models.DateField()
    method = models.CharField(max_length=10, choices=Method.choices)
    reference = models.CharField(max_length=50, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    # Set by the server from the signed-in user. Empty only for payments loaded by the startup seed.
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="payments_entered",
    )

    class Meta:
        db_table = "payments"
        ordering = ["-received_on", "-id"]
        constraints = [
            models.CheckConstraint(condition=models.Q(amount__gt=Decimal("0")), name="payment_amount_positive"),
        ]

    def __str__(self):
        return f"{self.fee}: {self.amount} on {self.received_on}"
