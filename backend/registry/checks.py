"""Startup safety checks (docs/BACKEND.md section 6.1).

They run before anything else (`manage.py check`, and automatically before `migrate`
and `runserver`), so a bad configuration stops the app early with a clear message.
"""
from datetime import date

from django.conf import settings
from django.core.checks import Error, register

MIN_SECRET_KEY_LENGTH = 50


def check_fixed_today_format():
    """REGISTRY_TODAY, when set, must be a valid YYYY-MM-DD date, whatever DEBUG is."""
    if not settings.REGISTRY_TODAY:
        return []
    try:
        date.fromisoformat(settings.REGISTRY_TODAY)
    except ValueError:
        return [
            Error(
                f"REGISTRY_TODAY '{settings.REGISTRY_TODAY}' is not a valid YYYY-MM-DD date.",
                id="registry.E006",
            )
        ]
    return []


def check_secret_key():
    """The secret key must be set, long enough and not the development placeholder."""
    secret_key = settings.SECRET_KEY
    if secret_key == settings.DEVELOPMENT_SECRET_KEY or len(secret_key) < MIN_SECRET_KEY_LENGTH:
        return [
            Error(
                f"DJANGO_SECRET_KEY is missing, too short (under {MIN_SECRET_KEY_LENGTH} characters) "
                "or still the development placeholder.",
                hint="Set DJANGO_SECRET_KEY to a long random value.",
                id="registry.E001",
            )
        ]
    return []


def check_allowed_hosts():
    """At least one allowed host must be listed."""
    if not settings.ALLOWED_HOSTS:
        return [Error("DJANGO_ALLOWED_HOSTS is empty.", id="registry.E002")]
    return []


def check_cors_origins():
    """CORS origins must be listed and must not include the wildcard."""
    origins = settings.CORS_ALLOWED_ORIGINS
    if not origins or "*" in origins:
        return [
            Error(
                "CORS_ALLOWED_ORIGINS is empty or contains '*'.",
                hint="List only the frontend origin, for example the Vercel URL.",
                id="registry.E003",
            )
        ]
    return []


def check_fixed_today_not_set():
    """A fixed REGISTRY_TODAY would freeze every fee status, so it is refused in production."""
    if settings.REGISTRY_TODAY:
        return [Error("REGISTRY_TODAY is set while DJANGO_DEBUG is off.", id="registry.E004")]
    return []


def check_demo_password():
    """The demo users must not use the local default password in production."""
    if settings.DEMO_STAFF_PASSWORD == settings.LOCAL_DEMO_PASSWORD_DEFAULT:
        return [
            Error(
                "DEMO_STAFF_PASSWORD is still the local default.",
                hint="Set a private password for the deployed demo users.",
                id="registry.E005",
            )
        ]
    return []


@register()
def check_registry_configuration(app_configs, **kwargs):
    """Collects every unsafe or invalid setting. Production-only rules apply when DJANGO_DEBUG is off."""
    # An invalid REGISTRY_TIME_ZONE never reaches this point: Django refuses it while loading settings.
    errors = check_fixed_today_format()
    if settings.PRODUCTION_MODE:
        errors += (
            check_secret_key()
            + check_allowed_hosts()
            + check_cors_origins()
            + check_fixed_today_not_set()
            + check_demo_password()
        )
    return errors
