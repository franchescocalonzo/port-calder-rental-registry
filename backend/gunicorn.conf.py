"""Gunicorn settings: the production web server."""
import logging
import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

# The host (Render) tells us which port to use through PORT.
bind = f"0.0.0.0:{os.environ.get('PORT', '8000')}"
workers = int(os.environ.get("WEB_CONCURRENCY", "2"))
# Our request middleware already writes one line per request, so gunicorn's access log would repeat it.
accesslog = None
errorlog = "-"


def when_ready(server):
    """Logs that the server is up, with the office time zone in use."""
    django.setup()
    from django.conf import settings

    from registry.logs import log_event

    log_event("startup", "server_started", logging.INFO, port=os.environ.get("PORT", "8000"), time_zone=settings.REGISTRY_TIME_ZONE)
