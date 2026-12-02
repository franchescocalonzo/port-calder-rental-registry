"""API views. Views stay thin: read the request, call a service, return the result."""
import logging

from django.db import Error as DatabaseError
from django.db import connection
from django.http import JsonResponse
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from registry.exceptions import NOT_FOUND_MESSAGE, SERVER_ERROR_MESSAGE, error_body
from registry.logs import log_event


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


def api_not_found(request, *args, **kwargs):
    """Standard JSON 404 for any unknown URL."""
    return JsonResponse(error_body("not_found", NOT_FOUND_MESSAGE), status=404)


def api_server_error(request, *args, **kwargs):
    """Standard JSON 500 for failures outside the API views."""
    return JsonResponse(error_body("server_error", SERVER_ERROR_MESSAGE), status=500)
