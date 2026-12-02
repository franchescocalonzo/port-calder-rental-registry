"""App configuration for the rental registry."""
from django.apps import AppConfig


class RegistryConfig(AppConfig):
    """Registers the registry app and its startup checks."""

    name = "registry"

    def ready(self):
        """Loads the startup safety checks so `manage.py check` runs them."""
        from registry import checks  # noqa: F401  (importing registers the checks)
