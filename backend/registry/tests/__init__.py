"""Tests for the registry app."""
import logging

# Keeps the test output readable. The app's log lines are checked through capture_logs(), not read from the console.
logging.getLogger("registry").propagate = False
logging.getLogger("registry").addHandler(logging.NullHandler())
