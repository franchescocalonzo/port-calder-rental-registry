"""Routes under /api/."""
from django.urls import path

from registry.views import HealthView

urlpatterns = [
    path("health/", HealthView.as_view(), name="health"),
]
