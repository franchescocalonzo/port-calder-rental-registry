"""Serializers shape the API output. They hold no business rules and run no queries.

Everything they read was already loaded by the services (docs/BACKEND.md section 4.7).
"""
import datetime

from rest_framework import serializers

from registry.models import Fee, Payment, Property, Unit
from registry.services.balances import describe_fee_totals

MONEY_FIELD_OPTIONS = {"max_digits": 12, "decimal_places": 2, "read_only": True}


def format_money(value):
    """Writes money the way the API promises: a string with two decimals, such as "250.00"."""
    return f"{value:.2f}"


def build_fee_totals(fee, today):
    """Amount paid, balance and status of a fee, from its already-loaded balance row."""
    return describe_fee_totals(fee.amount, fee.balance.amount_paid, fee.due_date, today)


class PropertyListSerializer(serializers.ModelSerializer):
    """One row of the properties list."""

    unit_count = serializers.IntegerField(read_only=True)
    outstanding_balance = serializers.DecimalField(**MONEY_FIELD_OPTIONS)
    overdue_balance = serializers.DecimalField(**MONEY_FIELD_OPTIONS)

    class Meta:
        model = Property
        fields = ["id", "code", "address", "unit_count", "outstanding_balance", "overdue_balance"]


class PaymentSerializer(serializers.ModelSerializer):
    """A payment, as shown in a fee's history. created_by is the username, or null for seed payments."""

    created_at = serializers.DateTimeField(read_only=True, default_timezone=datetime.timezone.utc)
    created_by = serializers.SlugRelatedField(slug_field="username", read_only=True)

    class Meta:
        model = Payment
        fields = ["id", "amount", "received_on", "method", "reference", "created_at", "created_by"]


class FeeSerializer(serializers.ModelSerializer):
    """A fee with what has been paid, what is left, its status and its payment history."""

    amount_paid = serializers.DecimalField(source="balance.amount_paid", max_digits=10, decimal_places=2, read_only=True)
    balance = serializers.SerializerMethodField()
    status = serializers.SerializerMethodField()
    payments = PaymentSerializer(many=True, read_only=True)

    class Meta:
        model = Fee
        fields = ["id", "year", "amount", "due_date", "amount_paid", "balance", "status", "payments"]

    def get_balance(self, fee):
        """What is still owed on the fee."""
        return format_money(build_fee_totals(fee, self.context["today"]).balance)

    def get_status(self, fee):
        """paid, partly_paid, unpaid or overdue, as of today in the office time zone."""
        return build_fee_totals(fee, self.context["today"]).status.value


class UnitSerializer(serializers.ModelSerializer):
    """A unit with its fees."""

    fees = FeeSerializer(many=True, read_only=True)

    class Meta:
        model = Unit
        fields = ["id", "label", "fees"]


class PropertyDetailSerializer(serializers.ModelSerializer):
    """The property screen: totals, units, fees and payment history."""

    outstanding_balance = serializers.DecimalField(**MONEY_FIELD_OPTIONS)
    units = UnitSerializer(many=True, read_only=True)

    class Meta:
        model = Property
        fields = ["id", "code", "address", "outstanding_balance", "units"]


def serialize_recorded_payment(recorded_payment):
    """The 201 body for a new payment: the payment plus the fee's updated totals."""
    body = dict(PaymentSerializer(recorded_payment.payment).data)
    totals = recorded_payment.totals
    body["fee"] = {
        "id": recorded_payment.payment.fee_id,
        "amount_paid": format_money(totals.amount_paid),
        "balance": format_money(totals.balance),
        "status": totals.status.value,
    }
    return body
