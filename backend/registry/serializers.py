"""Serializers shape the API output. They hold no business rules and run no queries.

Everything they read was already loaded by the services (docs/BACKEND.md section 4.7).
"""
import datetime

from rest_framework import serializers

from registry.models import Fee, Payment, Property, Unit
from registry.services.balances import describe_fee_totals, property_status, summarize_unit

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
    status = serializers.SerializerMethodField()

    class Meta:
        model = Property
        fields = ["id", "code", "address", "unit_count", "outstanding_balance", "overdue_balance", "status"]

    def get_status(self, registry_property):
        """paid, partly_paid, unpaid or overdue from the property's totals, or null when it has no fees."""
        status = property_status(
            registry_property.outstanding_balance,
            registry_property.overdue_balance,
            registry_property.amount_paid_total,
            registry_property.fee_count,
        )
        return status.value if status else None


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
    """A unit with its fees, what is owed on it in all, and one status word for the unit."""

    outstanding_balance = serializers.SerializerMethodField()
    status = serializers.SerializerMethodField()
    fees = FeeSerializer(many=True, read_only=True)

    class Meta:
        model = Unit
        fields = ["id", "label", "outstanding_balance", "status", "fees"]

    def summarize(self, unit):
        """Sums up the unit from its already-loaded fees."""
        today = self.context["today"]
        return summarize_unit([build_fee_totals(fee, today) for fee in unit.fees.all()])

    def get_outstanding_balance(self, unit):
        """What is still owed on all the unit's fees."""
        return format_money(self.summarize(unit).outstanding_balance)

    def get_status(self, unit):
        """paid, partly_paid, unpaid or overdue, or null when the unit has no fees."""
        status = self.summarize(unit).status
        return status.value if status else None


class PropertyDetailSerializer(serializers.ModelSerializer):
    """The property screen: totals, units, fees and payment history."""

    outstanding_balance = serializers.DecimalField(**MONEY_FIELD_OPTIONS)
    status = serializers.SerializerMethodField()
    as_of = serializers.SerializerMethodField()
    units = UnitSerializer(many=True, read_only=True)

    class Meta:
        model = Property
        fields = ["id", "code", "address", "outstanding_balance", "status", "as_of", "units"]

    def get_status(self, registry_property):
        """paid, partly_paid, unpaid or overdue from the property's totals, or null when it has no fees."""
        status = property_status(
            registry_property.outstanding_balance,
            registry_property.overdue_balance,
            registry_property.amount_paid_total,
            registry_property.fee_count,
        )
        return status.value if status else None

    def get_as_of(self, registry_property):
        """Today's date in the office time zone, so screens use the office's date, not the browser's."""
        return self.context["today"].isoformat()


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
