"""The API: response format, sign-in, properties, payments, upload, query counts and health."""
import io
import json
from unittest.mock import patch

from django.core.cache import cache
from django.db import connection
from django.test.utils import CaptureQueriesContext, override_settings
from rest_framework.test import APIClient, APITestCase

from registry.models import Fee, FeeBalance, Payment, Property, Unit
from registry.services.importing import MAX_UPLOAD_BYTES
from registry.tests.helpers import (
    DEMO_PASSWORD,
    SEED_TODAY,
    VALID_PAYMENT,
    client_for,
    ledger_matches_balance_table,
    load_seed,
    make_user,
)

# Every endpoint except login and health must refuse a request with no token.
PROTECTED_ENDPOINTS = [
    ("get", "/api/properties/"),
    ("get", "/api/properties/1/"),
    ("post", "/api/properties/"),
    ("post", "/api/properties/1/units/"),
    ("get", "/api/fee-schedule/"),
    ("post", "/api/fees/1/payments/"),
    ("post", "/api/import/"),
    ("get", "/api/auth/me/"),
    ("post", "/api/auth/logout/"),
]


@override_settings(REGISTRY_TODAY=SEED_TODAY)
class ApiTestCase(APITestCase):
    """Base class: seed data loaded, two staff users signed in, login throttle reset."""

    def setUp(self):
        """Loads the seed and signs in staff1 and staff2."""
        cache.clear()
        load_seed()
        self.staff1 = make_user("staff1")
        self.staff2 = make_user("staff2")
        self.client1 = client_for(self.staff1)
        self.client2 = client_for(self.staff2)

    def assert_error(self, response, status_code, code):
        """The response is the standard error: right status, right code, request id matching the header."""
        self.assertEqual(response.status_code, status_code)
        error = response.json()["error"]
        self.assertEqual(error["code"], code)
        self.assertTrue(error["message"])
        self.assertTrue(error["request_id"].startswith("req_"))
        self.assertEqual(error["request_id"], response["X-Request-ID"])
        return error

    def a_fee(self, code="P1", label="2B", year=2027):
        """A seed fee (default: P1/2B 2027, 262.00 with 100.00 paid)."""
        return Fee.objects.get(unit__property__code=code, unit__label=label, year=year)

    def payment_url(self, fee):
        """The URL for paying a fee."""
        return f"/api/fees/{fee.id}/payments/"


class ResponseFormatTests(ApiTestCase):
    """Every response follows the same conventions."""

    def test_errors_have_one_shape(self):
        """401, 404, 405, 400, 413 and 429 all return {error: {code, message, request_id}}."""
        self.assert_error(self.client.get("/api/properties/"), 401, "not_authenticated")
        self.assert_error(self.client1.get("/api/properties/99999/"), 404, "not_found")
        self.assert_error(self.client1.get("/api/no-such-page/"), 404, "not_found")
        self.assert_error(self.client1.delete("/api/properties/"), 405, "method_not_allowed")
        self.assert_error(self.client1.post(self.payment_url(self.a_fee()), {}, format="json"), 400, "validation_error")
        too_big = io.BytesIO(b" " * (MAX_UPLOAD_BYTES + 10))
        too_big.name = "big.json"
        self.assert_error(self.client1.post("/api/import/", {"file": too_big}, format="multipart"), 413, "payload_too_large")

    def test_throttled_login_uses_the_same_shape(self):
        """The 11th login attempt in a minute is a 429 with Retry-After."""
        responses = [self.client.post("/api/auth/login/", {"username": "x", "password": "y"}, format="json") for _ in range(11)]
        self.assertEqual([r.status_code for r in responses[:10]], [400] * 10)
        self.assert_error(responses[10], 429, "throttled")
        self.assertTrue(responses[10]["Retry-After"])

    def test_validation_errors_list_fields(self):
        """A 400 names each field with a list of messages."""
        response = self.client1.post(self.payment_url(self.a_fee()), {}, format="json")
        fields = response.json()["error"]["fields"]
        self.assertEqual(set(fields), {"amount", "received_on", "method"})
        self.assertTrue(all(isinstance(messages, list) for messages in fields.values()))

    def test_every_response_has_a_request_id_header(self):
        """Success and error responses both carry X-Request-ID, and each request gets a new one."""
        first = self.client1.get("/api/properties/")
        second = self.client1.get("/api/properties/")
        self.assertTrue(first["X-Request-ID"].startswith("req_"))
        self.assertNotEqual(first["X-Request-ID"], second["X-Request-ID"])

    def test_a_client_sent_request_id_is_ignored(self):
        """We never trust an id sent by the client."""
        response = self.client1.get("/api/properties/", HTTP_X_REQUEST_ID="req_fake")
        self.assertNotEqual(response["X-Request-ID"], "req_fake")

    def test_lists_are_wrapped_with_a_count(self):
        """The properties list is {count, results}."""
        body = self.client1.get("/api/properties/").json()
        self.assertEqual(set(body), {"count", "results"})
        self.assertEqual(body["count"], len(body["results"]))


class AuthTests(ApiTestCase):
    """Sign-in, sign-out and token checks."""

    def test_login_returns_a_token_that_works(self):
        """Valid credentials return {token, username}, and the token opens the API."""
        response = self.client.post("/api/auth/login/", {"username": "staff1", "password": DEMO_PASSWORD}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(set(response.json()), {"token", "username"})
        signed_in = APIClient(HTTP_AUTHORIZATION="Token " + response.json()["token"])
        self.assertEqual(signed_in.get("/api/auth/me/").json()["username"], "staff1")

    def test_wrong_password_is_refused_without_saying_which_part_was_wrong(self):
        """A wrong password and an unknown user get the same message."""
        for username in ("staff1", "nobody"):
            response = self.client.post("/api/auth/login/", {"username": username, "password": "wrong"}, format="json")
            error = self.assert_error(response, 400, "validation_error")
            self.assertEqual(error["fields"], {"non_field_errors": ["Wrong username or password."]})

    def test_missing_credentials_are_listed(self):
        """An empty login body asks for both fields."""
        response = self.client.post("/api/auth/login/", {}, format="json")
        self.assertEqual(set(response.json()["error"]["fields"]), {"username", "password"})

    def test_every_other_endpoint_needs_a_token(self):
        """No token, or a made-up token, gets 401 everywhere."""
        for method, url in PROTECTED_ENDPOINTS:
            for client in (APIClient(), APIClient(HTTP_AUTHORIZATION="Token made-up")):
                with self.subTest(url=url):
                    self.assert_error(getattr(client, method)(url), 401, "not_authenticated")

    def test_logout_ends_the_token(self):
        """After logout the token no longer works, but other users' tokens do."""
        response = self.client1.post("/api/auth/logout/")
        self.assertEqual((response.status_code, response.content), (204, b""))
        self.assertEqual(self.client1.get("/api/properties/").status_code, 401)
        self.assertEqual(self.client2.get("/api/properties/").status_code, 200)


class PropertyEndpointTests(ApiTestCase):
    """The properties list and the property screen."""

    def test_list_shows_totals_for_each_property(self):
        """Address, unit count, outstanding and overdue balance for the three seed properties."""
        results = self.client1.get("/api/properties/").json()["results"]
        self.assertEqual(
            [(r["code"], r["unit_count"], r["outstanding_balance"], r["overdue_balance"]) for r in results],
            [("P1", 4, "936.00", "250.00"), ("P2", 3, "780.00", "125.00"), ("P3", 4, "1036.00", "250.00")],
        )

    def test_search_matches_the_address_ignoring_case(self):
        """?search= filters the list, and no match gives an empty list."""
        found = self.client1.get("/api/properties/?search=HARBOR").json()
        self.assertEqual([r["code"] for r in found["results"]], ["P2"])
        self.assertEqual(self.client1.get("/api/properties/?search=zzz").json(), {"count": 0, "results": []})

    def test_detail_shows_units_fees_status_and_history(self):
        """The property screen has every field the frontend needs."""
        property_id = Property.objects.get(code="P1").id
        body = self.client1.get(f"/api/properties/{property_id}/").json()
        self.assertEqual(set(body), {"id", "code", "address", "outstanding_balance", "status", "as_of", "units"})
        self.assertEqual(body["as_of"], SEED_TODAY)
        self.assertEqual([u["label"] for u in body["units"]], ["1A", "1B", "2A", "2B"])
        fee = next(u for u in body["units"] if u["label"] == "1B")["fees"][0]
        self.assertEqual(
            {key: fee[key] for key in ("year", "amount", "due_date", "amount_paid", "balance", "status")},
            {"year": 2026, "amount": "250.00", "due_date": "2026-07-01", "amount_paid": "250.00", "balance": "0.00", "status": "paid"},
        )
        self.assertEqual([p["amount"] for p in fee["payments"]], ["149.89", "70.07", "30.04"])
        self.assertEqual(set(fee["payments"][0]), {"id", "amount", "received_on", "method", "reference", "created_at", "created_by"})
        self.assertIsNone(fee["payments"][0]["created_by"])

    def test_each_property_has_one_status_word_that_follows_what_is_owed(self):
        """Overdue when anything is overdue, then partly paid, unpaid or paid, from what has been paid and what is owed."""
        listed = {row["code"]: row["status"] for row in self.client1.get("/api/properties/").json()["results"]}
        self.assertEqual(listed, {"P1": "overdue", "P2": "overdue", "P3": "overdue"})
        detail = self.client1.get(f"/api/properties/{Property.objects.get(code='P1').id}/").json()
        self.assertEqual(detail["status"], "overdue")
        # Paying the one overdue fee (P1 / 2A / 2026) leaves only fees that are not due yet.
        fee = Fee.objects.get(unit__property__code="P1", unit__label="2A", year=2026)
        self.client1.post(self.payment_url(fee), {**VALID_PAYMENT, "amount": "250.00"}, format="json")
        detail = self.client1.get(f"/api/properties/{Property.objects.get(code='P1').id}/").json()
        self.assertEqual(detail["status"], "partly_paid")

    def test_each_unit_has_a_total_and_one_status_word(self):
        """P1: 1A paid, 1B partly paid (2026 paid, 2027 not due yet), 2A overdue, 2B partly paid."""
        body = self.client1.get(f"/api/properties/{Property.objects.get(code='P1').id}/").json()
        summary = {u["label"]: (u["status"], u["outstanding_balance"]) for u in body["units"]}
        self.assertEqual(summary, {
            "1A": ("paid", "0.00"), "1B": ("partly_paid", "262.00"),
            "2A": ("overdue", "512.00"), "2B": ("partly_paid", "162.00"),
        })

    def test_detail_statuses_for_the_seed(self):
        """Overdue, partly paid and unpaid show up where the seed says they should."""
        body = self.client1.get(f"/api/properties/{Property.objects.get(code='P2').id}/").json()
        status_by_fee = {(u["label"], f["year"]): f["status"] for u in body["units"] for f in u["fees"]}
        self.assertEqual(status_by_fee[("A", 2026)], "overdue")
        self.assertEqual(status_by_fee[("C", 2027)], "partly_paid")
        self.assertEqual(status_by_fee[("B", 2027)], "unpaid")


class PaymentEndpointTests(ApiTestCase):
    """Recording payments through the API."""

    def test_a_valid_payment_returns_201_with_the_new_totals(self):
        """The response has the payment and the fee's updated amount paid, balance and status."""
        fee = self.a_fee()
        response = self.client1.post(self.payment_url(fee), VALID_PAYMENT, format="json")
        self.assertEqual(response.status_code, 201)
        body = response.json()
        self.assertEqual((body["amount"], body["created_by"]), ("50.00", "staff1"))
        self.assertEqual(body["fee"], {"id": fee.id, "amount_paid": "150.00", "balance": "112.00", "status": "partly_paid"})

    def test_the_balance_on_the_property_screen_updates(self):
        """After a payment, the property detail shows the new balance."""
        fee = self.a_fee()
        # Dated after the seed payment on this fee, so it is the newest in the history.
        self.client1.post(self.payment_url(fee), {**VALID_PAYMENT, "amount": "162.00", "received_on": "2026-11-15"}, format="json")
        body = self.client1.get(f"/api/properties/{fee.unit.property_id}/").json()
        shown = next(f for u in body["units"] if u["label"] == "2B" for f in u["fees"] if f["year"] == 2027)
        self.assertEqual((shown["balance"], shown["status"]), ("0.00", "paid"))
        self.assertEqual(shown["payments"][0]["created_by"], "staff1")

    def test_the_server_sets_created_by_not_the_client(self):
        """A created_by in the request body is ignored."""
        response = self.client1.post(self.payment_url(self.a_fee()), {**VALID_PAYMENT, "created_by": "staff2"}, format="json")
        self.assertEqual(response.json()["created_by"], "staff1")

    def test_two_users_can_each_record_a_payment(self):
        """The history shows who entered each one."""
        fee = self.a_fee()
        self.client1.post(self.payment_url(fee), {**VALID_PAYMENT, "amount": "10.00"}, format="json")
        self.client2.post(self.payment_url(fee), {**VALID_PAYMENT, "amount": "20.00"}, format="json")
        entered_by = set(Payment.objects.filter(fee=fee).values_list("created_by__username", flat=True))
        self.assertEqual(entered_by, {None, "staff1", "staff2"})

    def test_overpayment_is_a_field_error_on_amount(self):
        """Overpaying is refused with a message on the amount field, and nothing changes."""
        fee = self.a_fee()
        before = Payment.objects.count()
        response = self.client1.post(self.payment_url(fee), {**VALID_PAYMENT, "amount": "500.00"}, format="json")
        error = self.assert_error(response, 400, "validation_error")
        self.assertEqual(error["fields"]["amount"], ["Payment of 500.00 is more than the remaining balance of 162.00."])
        self.assertEqual(Payment.objects.count(), before)
        self.assertTrue(ledger_matches_balance_table())

    def test_unknown_fee_and_a_non_object_body(self):
        """An unknown fee is a 404, and a list instead of an object is a clear 400."""
        self.assert_error(self.client1.post("/api/fees/999999/payments/", VALID_PAYMENT, format="json"), 404, "not_found")
        response = self.client1.post(self.payment_url(self.a_fee()), [1, 2], format="json")
        self.assertIn("non_field_errors", self.assert_error(response, 400, "validation_error")["fields"])


class UploadEndpointTests(ApiTestCase):
    """Uploading a registry file."""

    def upload(self, client, content):
        """Posts a file to the import endpoint."""
        uploaded = io.BytesIO(content if isinstance(content, bytes) else json.dumps(content).encode())
        uploaded.name = "registry.json"
        return client.post("/api/import/", {"file": uploaded}, format="multipart")

    def test_a_good_file_is_imported_and_a_repeat_is_skipped(self):
        """The summary counts what was created, and uploading the file again creates nothing."""
        data = {
            "properties": [{"id": "P20", "address": "20 Upload Way", "units": [{"label": "1", "fees": [{"year": 2026, "amount": "80.00", "due_date": "2026-07-01"}]}]}],
            "payments": [{"property": "P20", "unit": "1", "year": 2026, "amount": "30.00", "received_on": "2026-05-01", "method": "check", "reference": "9"}],
        }
        first = self.upload(self.client2, data).json()
        self.assertEqual((first["properties_created"], first["payments_created"], first["payments_skipped"]), (1, 1, 0))
        self.assertEqual(Payment.objects.get(fee__unit__property__code="P20").created_by, self.staff2)
        self.assertEqual(self.upload(self.client2, data).json()["payments_skipped"], 1)

    def test_a_broken_file_saves_nothing_and_lists_the_problems(self):
        """Problems come back keyed by location."""
        before = (Property.objects.count(), Payment.objects.count())
        bad = {"properties": [], "payments": [{"property": "P1", "unit": "1A", "year": 2026, "amount": "abc", "received_on": "2026-05-02", "method": "cash"}]}
        error = self.assert_error(self.upload(self.client1, bad), 400, "validation_error")
        self.assertIn("payments[0].amount", error["fields"])
        self.assertEqual((Property.objects.count(), Payment.objects.count()), before)

    def test_not_json_and_no_file(self):
        """Text that isn't JSON, and a request with no file, both get a message on the file field."""
        error = self.assert_error(self.upload(self.client1, b"hello"), 400, "validation_error")
        self.assertEqual(error["fields"], {"file": ["The file is not valid JSON."]})
        response = self.client1.post("/api/import/", {}, format="multipart")
        self.assertEqual(self.assert_error(response, 400, "validation_error")["fields"], {"file": ["Choose a file to upload."]})


class QueryCountTests(ApiTestCase):
    """The number of database queries does not grow with the data."""

    def count_queries(self, url):
        """How many queries one GET takes."""
        with CaptureQueriesContext(connection) as queries:
            self.client1.get(url)
        return len(queries)

    def test_list_and_detail_use_a_fixed_number_of_queries(self):
        """2 for the list and 5 for the detail, before and after adding more properties."""
        property_id = Property.objects.get(code="P1").id
        before = (self.count_queries("/api/properties/"), self.count_queries(f"/api/properties/{property_id}/"))
        self.assertEqual(before, (2, 5))
        for number in range(3):
            registry_property = Property.objects.create(code=f"Q{number}", address=f"{number} Query Lane")
            for label in ("A", "B", "C"):
                fee = Fee.objects.create(
                    unit=Unit.objects.create(property=registry_property, label=label),
                    year=2026, amount="100.00", due_date="2026-07-01",
                )
                FeeBalance.objects.create(fee=fee)
        after = (self.count_queries("/api/properties/"), self.count_queries(f"/api/properties/{property_id}/"))
        self.assertEqual(after, before)


class HealthTests(ApiTestCase):
    """The health check used by the hosting platform."""

    def test_health_needs_no_token(self):
        """A healthy app answers 200 to anyone."""
        response = APIClient().get("/api/health/")
        self.assertEqual((response.status_code, response.json()), (200, {"status": "ok"}))

    def test_health_is_503_when_the_database_is_down(self):
        """If the database can't be reached the answer is the standard 503."""
        with patch("registry.views.database_is_reachable", return_value=False):
            self.assert_error(APIClient().get("/api/health/"), 503, "service_unavailable")
