"""Reading a property with everything the property screen needs (docs/BACKEND.md section 4.7)."""
from django.db.models import Prefetch

from registry.exceptions import RecordNotFound
from registry.models import Fee, Payment, Property, Unit
from registry.services.balances import annotate_property_totals


def build_detail_prefetches():
    """Loads units, fees (with their balance) and payments (with who entered them) in a fixed number of queries."""
    payments = Payment.objects.select_related("created_by")
    fees = Fee.objects.select_related("balance").prefetch_related(Prefetch("payments", queryset=payments))
    return Prefetch("units", queryset=Unit.objects.prefetch_related(Prefetch("fees", queryset=fees)))


def get_property_detail(property_id, today):
    """Returns one property with its totals, units, fees and payment history. Raises RecordNotFound."""
    properties = annotate_property_totals(Property.objects.filter(pk=property_id), today)
    registry_property = properties.prefetch_related(build_detail_prefetches()).first()
    if registry_property is None:
        raise RecordNotFound(f"Property {property_id} does not exist.")
    return registry_property
