"""Token authentication that also tells the logs who is signed in."""
from rest_framework.authentication import TokenAuthentication

from registry.logs import current_username


class LoggingTokenAuthentication(TokenAuthentication):
    """Normal DRF token authentication, plus: every log line of the request carries the username."""

    def authenticate(self, request):
        """Checks the Authorization header and remembers the user for the log lines."""
        result = super().authenticate(request)
        if result is not None:
            user, _token = result
            current_username.set(user.get_username())
        return result
