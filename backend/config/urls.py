"""Root URL routes: everything lives under /api/."""
from django.urls import include, path, re_path

from registry import views

urlpatterns = [
    path("api/", include("registry.urls")),
    # Any other /api/ path gets the standard JSON 404, even when DEBUG is on.
    re_path(r"^api/.*$", views.api_not_found),
]

handler404 = "registry.views.api_not_found"
handler500 = "registry.views.api_server_error"
