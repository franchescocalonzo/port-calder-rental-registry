"""Startup safety checks and the key=value log format."""
import io
import logging

from django.conf import settings
from django.test import SimpleTestCase, TestCase, override_settings
from rest_framework.test import APIClient

from registry.checks import check_registry_configuration
from registry.logs import format_log_value, log_event
from registry.tests.helpers import (
    DEMO_PASSWORD,
    SEED_TODAY,
    VALID_PAYMENT,
    capture_logs,
    client_for,
    load_seed,
    make_fee,
    make_user,
)

SAFE_PRODUCTION_SETTINGS = {
    "PRODUCTION_MODE": True,
    "SECRET_KEY": "k" * 60,
    "ALLOWED_HOSTS": ["registry.example.com"],
    "CORS_ALLOWED_ORIGINS": ["https://registry.example.vercel.app"],
    "REGISTRY_TODAY": "",
    "DEMO_STAFF_PASSWORD": "a-private-demo-password",
}


def failed_check_ids(**changed_settings):
    """The ids of the startup checks that fail with safe production settings changed as given."""
    with override_settings(**{**SAFE_PRODUCTION_SETTINGS, **changed_settings}):
        return sorted(error.id for error in check_registry_configuration(None))


class StartupCheckTests(SimpleTestCase):
    """Unsafe production settings stop the app (docs/BACKEND.md section 6.1)."""

    def test_safe_production_settings_pass(self):
        """With everything set properly there is nothing to report."""
        self.assertEqual(failed_check_ids(), [])

    def test_each_unsafe_setting_is_caught(self):
        """One check fails for each unsafe production setting."""
        unsafe_cases = {
            "registry.E001": {"SECRET_KEY": settings.DEVELOPMENT_SECRET_KEY},
            "registry.E001 (too short)": {"SECRET_KEY": "short"},
            "registry.E002": {"ALLOWED_HOSTS": []},
            "registry.E003 (empty)": {"CORS_ALLOWED_ORIGINS": []},
            "registry.E003 (wildcard)": {"CORS_ALLOWED_ORIGINS": ["*"]},
            "registry.E004": {"REGISTRY_TODAY": "2026-11-20"},
            "registry.E005": {"DEMO_STAFF_PASSWORD": settings.LOCAL_DEMO_PASSWORD_DEFAULT},
        }
        for name, changes in unsafe_cases.items():
            with self.subTest(case=name):
                self.assertEqual(failed_check_ids(**changes), [name.split(" ")[0]])

    def test_a_badly_formatted_fixed_date_is_caught_even_in_debug(self):
        """REGISTRY_TODAY must be YYYY-MM-DD whatever DEBUG is."""
        self.assertEqual(failed_check_ids(PRODUCTION_MODE=False, REGISTRY_TODAY="20-11-2026"), ["registry.E006"])

    def test_debug_mode_allows_the_development_defaults(self):
        """Locally the placeholder secret and empty CORS list are fine."""
        self.assertEqual(
            failed_check_ids(PRODUCTION_MODE=False, SECRET_KEY=settings.DEVELOPMENT_SECRET_KEY, ALLOWED_HOSTS=[], CORS_ALLOWED_ORIGINS=[]),
            [],
        )


class LogFormatTests(SimpleTestCase):
    """The key=value format (docs/BACKEND.md section 6.2)."""

    def test_values_with_spaces_or_quotes_are_quoted(self):
        """Plain values stay plain; anything that would break the line is quoted and escaped."""
        self.assertEqual(format_log_value("plain"), "plain")
        self.assertEqual(format_log_value(None), "-")
        self.assertEqual(format_log_value(""), '""')
        self.assertEqual(format_log_value("two words"), '"two words"')
        self.assertEqual(format_log_value('say "hi"'), '"say \\"hi\\""')
        self.assertEqual(format_log_value("a=b"), '"a=b"')
        self.assertEqual(format_log_value("line1\nline2"), '"line1\\nline2"')

    def test_a_line_has_the_base_fields_in_order(self):
        """time, level, process, event, request_id and user come first, then the extra fields."""
        with capture_logs() as read_log:
            log_event("balance", "rebuilt", fees_checked=21, note="all good")
        line = read_log().strip()
        keys = [part.split("=")[0] for part in line.replace('"all good"', "all_good").split(" ")]
        self.assertEqual(keys, ["time", "level", "process", "event", "request_id", "user", "fees_checked", "note"])
        self.assertIn('level=INFO process=balance event=rebuilt request_id=- user=- fees_checked=21 note="all good"', line)
        self.assertRegex(line, r"^time=\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z ")

    def test_unknown_processes_and_reserved_names_are_refused(self):
        """Only the fixed process names are allowed, and base fields can't be overwritten."""
        with self.assertRaises(ValueError):
            log_event("made_up", "thing")
        with self.assertRaises(ValueError):
            log_event("payment", "recorded", time="my own time")

    def test_warning_level_is_written(self):
        """The level shows in the line."""
        with capture_logs() as read_log:
            log_event("payment", "rejected", logging.WARNING, fee_id=1)
        self.assertIn("level=WARNING process=payment event=rejected", read_log())


@override_settings(REGISTRY_TODAY=SEED_TODAY)
class RequestLoggingTests(TestCase):
    """What the API writes to the log while handling requests."""

    def setUp(self):
        """Seed data and a signed-in user."""
        load_seed()
        self.user = make_user("staff1")
        self.client1 = client_for(self.user)

    def test_a_payment_logs_one_line_with_the_request_id_of_the_response(self):
        """The payment line and the request line share the id from the X-Request-ID header."""
        fee = make_fee("250.00")
        with capture_logs() as read_log:
            response = self.client1.post(f"/api/fees/{fee.id}/payments/", VALID_PAYMENT, format="json")
        request_id = response["X-Request-ID"]
        lines = [line for line in read_log().splitlines() if f"request_id={request_id}" in line]
        payment_line = next(line for line in lines if "process=payment" in line)
        self.assertIn("event=recorded", payment_line)
        self.assertIn("user=staff1", payment_line)
        self.assertIn(f"fee_id={fee.id} amount=50.00 method=check balance=200.00", payment_line)
        request_line = next(line for line in lines if "process=request" in line)
        self.assertIn("method=POST", request_line)
        self.assertIn("status=201", request_line)

    def test_a_rejected_payment_is_logged_as_a_warning(self):
        """The log says which field failed."""
        fee = make_fee("250.00")
        with capture_logs() as read_log:
            self.client1.post(f"/api/fees/{fee.id}/payments/", {**VALID_PAYMENT, "amount": "999.00"}, format="json")
        self.assertIn("level=WARNING process=payment event=rejected", read_log())
        self.assertIn("reason=amount", read_log())

    def test_login_is_logged_without_the_password_or_the_token(self):
        """A failed and a successful login are logged, and no secret reaches the log."""
        with capture_logs() as read_log:
            APIClient().post("/api/auth/login/", {"username": "staff1", "password": "not-the-password"}, format="json")
            response = APIClient().post("/api/auth/login/", {"username": "staff1", "password": DEMO_PASSWORD}, format="json")
        log_text = read_log()
        self.assertIn("process=auth event=login_failed", log_text)
        self.assertIn("process=auth event=login_succeeded", log_text)
        for secret in ("not-the-password", DEMO_PASSWORD, response.json()["token"]):
            self.assertNotIn(secret, log_text)

    def test_a_successful_health_check_is_not_logged(self):
        """Hosts call the health check often, so only failures are logged."""
        with capture_logs() as read_log:
            APIClient().get("/api/health/")
        self.assertEqual(read_log(), "")

    def test_an_import_is_logged_from_start_to_finish(self):
        """Started and finished lines, with the source."""
        file = io.BytesIO(b'{"properties": [], "payments": []}')
        file.name = "empty.json"
        with capture_logs() as read_log:
            self.client1.post("/api/import/", {"file": file}, format="multipart")
        log_text = read_log()
        self.assertIn("process=import event=started", log_text)
        self.assertIn("process=import event=finished", log_text)
        self.assertIn("source=upload", log_text)
