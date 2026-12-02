"""Django settings for the Port Calder rental registry.

Every environment-specific value comes from an environment variable
(see DESIGN.md section 6), so the same code runs locally, in Docker and on Render.
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# Fallback values. The startup checks (registry/checks.py) refuse the secret
# key and the demo password below whenever DJANGO_DEBUG is off.
DEVELOPMENT_SECRET_KEY = "development-only-insecure-secret-key-do-not-use-in-production"
LOCAL_DEMO_PASSWORD_DEFAULT = "local-demo-password"
DEFAULT_OFFICE_TIME_ZONE = "America/New_York"
LOCAL_FRONTEND_ORIGIN = "http://localhost:5173"


def read_bool(name, default):
    """Reads a true/false environment variable ("1", "true", "yes", "on" mean true)."""
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def read_list(name):
    """Reads a comma-separated environment variable as a list without empty items."""
    raw_value = os.environ.get(name, "")
    return [item.strip() for item in raw_value.split(",") if item.strip()]


def build_database_settings():
    """Builds the PostgreSQL settings from the POSTGRES_* environment variables."""
    options = {}
    ssl_mode = os.environ.get("POSTGRES_SSLMODE")
    if ssl_mode:
        # Hosted databases (for example Neon) require an encrypted connection.
        options["sslmode"] = ssl_mode
    return {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("POSTGRES_DB", "registry"),
        "USER": os.environ.get("POSTGRES_USER", "registry"),
        "PASSWORD": os.environ.get("POSTGRES_PASSWORD", "registry"),
        "HOST": os.environ.get("POSTGRES_HOST", "localhost"),
        "PORT": os.environ.get("POSTGRES_PORT", "5432"),
        "OPTIONS": options,
    }


# --- Core --------------------------------------------------------------------

# Defaults to off, so forgetting the variable fails safe in production.
DEBUG = read_bool("DJANGO_DEBUG", False)
# Decided once from the environment. The startup checks use this instead of DEBUG,
# because Django's test runner switches DEBUG off while tests run.
PRODUCTION_MODE = not DEBUG
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY") or DEVELOPMENT_SECRET_KEY
ALLOWED_HOSTS = read_list("DJANGO_ALLOWED_HOSTS")

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "rest_framework",
    "rest_framework.authtoken",
    "corsheaders",
    "registry",
]

# No sessions, admin or CSRF: the API only uses token authentication.
MIDDLEWARE = [
    "registry.middleware.RequestContextMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

# The API authenticates with tokens in a header, never with cookies, so CSRF
# protection has nothing to protect (docs/BACKEND.md 4.5).
SILENCED_SYSTEM_CHECKS = ["security.W003"]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

DATABASES = {"default": build_database_settings()}

# --- Dates and time ------------------------------------------------------------

# The office's own time zone decides when a fee becomes overdue (docs/BACKEND.md 4.6).
# Business logic never names a zone: it only calls current_date().
REGISTRY_TIME_ZONE = os.environ.get("REGISTRY_TIME_ZONE") or DEFAULT_OFFICE_TIME_ZONE
TIME_ZONE = REGISTRY_TIME_ZONE
USE_TZ = True
USE_I18N = False

# A fixed "today" for tests and demos. The startup checks refuse it in production.
REGISTRY_TODAY = os.environ.get("REGISTRY_TODAY", "").strip()

# --- Seed data -----------------------------------------------------------------

# Where `manage.py seed_registry` reads the registry file from.
SEED_FILE_PATH = os.environ.get("SEED_FILE_PATH") or str(BASE_DIR.parent / "seed" / "registry.json")

# --- Demo users ----------------------------------------------------------------

DEMO_STAFF_PASSWORD = os.environ.get("DEMO_STAFF_PASSWORD", "")

# --- Django REST Framework -----------------------------------------------------

REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": [
        "rest_framework.parsers.JSONParser",
        "rest_framework.parsers.MultiPartParser",
    ],
    "DEFAULT_AUTHENTICATION_CLASSES": ["registry.authentication.LoggingTokenAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_THROTTLE_RATES": {"login": "10/min"},
    "EXCEPTION_HANDLER": "registry.exceptions.api_exception_handler",
}

# --- CORS ----------------------------------------------------------------------

# Production lists only the Vercel origin. Never "*" (checked at startup).
CORS_ALLOWED_ORIGINS = read_list("CORS_ALLOWED_ORIGINS") or ([LOCAL_FRONTEND_ORIGIN] if DEBUG else [])
# Lets browser code read the request id, so users can quote it to support.
CORS_EXPOSE_HEADERS = ["X-Request-ID"]

# --- HTTPS (production only) ---------------------------------------------------

if not DEBUG:
    # The host (Render) ends HTTPS and tells us through this header.
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = True
    # Health checks from the host must not be redirected.
    SECURE_REDIRECT_EXEMPT = [r"^api/health/$"]
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True

# --- Logging -------------------------------------------------------------------

LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").upper()

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"key_value": {"()": "registry.logs.KeyValueFormatter"}},
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "stream": "ext://sys.stdout",
            "formatter": "key_value",
        }
    },
    "root": {"handlers": ["console"], "level": LOG_LEVEL},
    "loggers": {
        # Send Django's own logs through our formatter instead of its plain-text default.
        "django": {"handlers": ["console"], "level": "INFO", "propagate": False},
        # Our request middleware already writes one line per request (including 404s),
        # so only real server errors (5xx, with the traceback) are kept from these two.
        "django.request": {"handlers": ["console"], "level": "ERROR", "propagate": False},
        "django.server": {"handlers": ["console"], "level": "WARNING", "propagate": False},
    },
}
