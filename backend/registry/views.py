"""API views. Views stay thin: read the request, call a service, return the result."""
import logging
from collections.abc import Mapping

from django.contrib.auth import authenticate
from django.db import Error as DatabaseError
from django.db import connection
from django.http import JsonResponse
from rest_framework.authtoken.models import Token
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from registry.exceptions import (
    NOT_FOUND_MESSAGE,
    SERVER_ERROR_MESSAGE,
    PayloadTooLarge,
    ServiceValidationError,
    error_body,
)
from registry.logs import current_username, log_event
from registry.serializers import (
    PropertyDetailSerializer,
    PropertyListSerializer,
    serialize_recorded_payment,
)
from registry.models import Property
from registry.services.balances import annotate_property_totals, current_date, list_properties_with_totals
from registry.services.importing import MAX_UPLOAD_BYTES, import_registry, parse_registry_json
from registry.services.payments import record_payment
from registry.services.properties import get_property_detail
from registry.services.registration import add_unit, fee_schedule_for_new_unit, register_property

MAX_SEARCH_LENGTH = 100
# A little room for the multipart envelope around a file of MAX_UPLOAD_BYTES.
MAX_UPLOAD_REQUEST_BYTES = MAX_UPLOAD_BYTES + 64 * 1024


def require_json_object(data):
    """Makes sure the request body is an object (not a list or a plain value)."""
    if not isinstance(data, Mapping):
        raise ServiceValidationError({"non_field_errors": ["Send the data as a JSON object."]})
    return data


# --- Health ----------------------------------------------------------------------


def database_is_reachable():
    """Runs a trivial query to confirm the database answers."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        return True
    except DatabaseError:
        return False


class HealthView(APIView):
    """Public health check used by the hosting platform. Needs no token."""

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = []

    def get(self, request):
        """Answers 200 when the app and the database respond, 503 otherwise."""
        if database_is_reachable():
            return Response({"status": "ok"})
        log_event("health", "failed", logging.ERROR, reason="database_unreachable")
        body = error_body("service_unavailable", "The service is not ready.")
        return Response(body, status=503)


# --- Sign-in ---------------------------------------------------------------------


def read_credentials(data):
    """Reads the username and password from the login body, or says which one is missing."""
    data = require_json_object(data)
    username = data.get("username")
    password = data.get("password")
    errors = {}
    if not isinstance(username, str) or not username.strip():
        errors["username"] = ["Enter your username."]
    if not isinstance(password, str) or not password:
        errors["password"] = ["Enter your password."]
    if errors:
        raise ServiceValidationError(errors)
    return username.strip(), password


class LoginView(APIView):
    """Exchanges a username and password for a token. Public, and rate limited."""

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request):
        """Returns {token, username}, or the standard 400 for wrong credentials."""
        username, password = read_credentials(request.data)
        user = authenticate(username=username, password=password)
        if user is None:
            log_event("auth", "login_failed", logging.WARNING, username=username, reason="wrong_credentials")
            raise ServiceValidationError({"non_field_errors": ["Wrong username or password."]})
        token, _created = Token.objects.get_or_create(user=user)
        request.user = user
        current_username.set(user.get_username())
        log_event("auth", "login_succeeded")
        return Response({"token": token.key, "username": user.get_username()})


class LogoutView(APIView):
    """Deletes the caller's token, so it can't be used again."""

    def post(self, request):
        """Answers 204 with no body."""
        request.auth.delete()
        log_event("auth", "logout")
        return Response(status=204)


class MeView(APIView):
    """Tells the frontend who is signed in."""

    def get(self, request):
        """Returns {id, username} for the token in the request."""
        return Response({"id": request.user.id, "username": request.user.get_username()})


# --- Properties ------------------------------------------------------------------


class PropertyListView(APIView):
    """The properties list with unit counts and balances (?search= filters the address), and adding a property."""

    def get(self, request):
        """Returns {count, results}."""
        search = request.query_params.get("search", "").strip()[:MAX_SEARCH_LENGTH]
        properties = list_properties_with_totals(current_date(), search)
        results = PropertyListSerializer(properties, many=True).data
        return Response({"count": len(results), "results": results})

    def post(self, request):
        """Adds a property with its units and their fees (optional "fees" rows). Returns 201 with the new list row."""
        new_property = register_property(require_json_object(request.data))
        row = annotate_property_totals(Property.objects.filter(pk=new_property.pk), current_date()).get()
        return Response(PropertyListSerializer(row).data, status=201)


class PropertyUnitsView(APIView):
    """Adds a unit to an existing property."""

    def post(self, request, property_id):
        """Returns 201 with the new unit and how many fees it was given."""
        unit, fees_created = add_unit(property_id, require_json_object(request.data))
        return Response({"id": unit.id, "label": unit.label, "fees_created": fees_created}, status=201)


class FeeScheduleView(APIView):
    """The fees a new unit gets by default, used to pre-fill the fee rows of the add forms."""

    def get(self, request):
        """Returns {count, as_of, results}: each row's year, amount and due_date (only years still ahead) and today's office date."""
        today = current_date()
        schedule = fee_schedule_for_new_unit(today)
        results = [
            {"year": row.year, "amount": f"{row.amount:.2f}", "due_date": row.due_date.isoformat()} for row in schedule
        ]
        return Response({"count": len(results), "as_of": today.isoformat(), "results": results})


class PropertyDetailView(APIView):
    """One property with its units, fees, statuses and payment history."""

    def get(self, request, property_id):
        """Returns the property, or the standard 404."""
        today = current_date()
        registry_property = get_property_detail(property_id, today)
        return Response(PropertyDetailSerializer(registry_property, context={"today": today}).data)


# --- Payments and import ---------------------------------------------------------


class FeePaymentView(APIView):
    """Records a payment against a fee."""

    def post(self, request, fee_id):
        """Returns 201 with the payment and the fee's new totals, or the standard 400/404."""
        recorded_payment = record_payment(fee_id, require_json_object(request.data), request.user)
        return Response(serialize_recorded_payment(recorded_payment), status=201)


class ImportView(APIView):
    """Imports a registry file uploaded by staff (same format as the seed file)."""

    parser_classes = [MultiPartParser]

    def post(self, request):
        """Returns the import summary, or the standard error with every problem listed."""
        # 1. Refuse an oversized upload from the declared size, before reading the body.
        declared_size = int(request.META.get("CONTENT_LENGTH") or 0)
        if declared_size > MAX_UPLOAD_REQUEST_BYTES:
            raise PayloadTooLarge()
        # 2. Make sure a file was actually sent.
        uploaded_file = request.FILES.get("file")
        if uploaded_file is None:
            raise ServiceValidationError({"file": ["Choose a file to upload."]})
        # 3. Read it and import it all-or-nothing, crediting the signed-in user.
        data = parse_registry_json(uploaded_file.read())
        return Response(import_registry(data, user=request.user, source="upload"))


# --- Not found and server error pages --------------------------------------------


def api_not_found(request, *args, **kwargs):
    """Standard JSON 404 for any unknown URL."""
    return JsonResponse(error_body("not_found", NOT_FOUND_MESSAGE), status=404)


def api_server_error(request, *args, **kwargs):
    """Standard JSON 500 for failures outside the API views."""
    return JsonResponse(error_body("server_error", SERVER_ERROR_MESSAGE), status=500)
