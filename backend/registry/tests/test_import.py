"""The registry import (seed and upload) and the management commands."""
import copy
from io import StringIO

from django.contrib.auth import authenticate, get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from registry.exceptions import PayloadTooLarge, ServiceValidationError
from registry.models import Fee, Payment, Property
from registry.services.importing import MAX_UPLOAD_BYTES, import_registry, parse_registry_json
from registry.tests.helpers import (
    DEMO_PASSWORD,
    SEED_TODAY,
    ledger_matches_balance_table,
    load_seed,
    make_user,
    read_seed_data,
)

NEW_PROPERTY = {
    "id": "P9",
    "address": "9 Test Road",
    "units": [{"label": "1", "fees": [{"year": 2026, "amount": "100.00", "due_date": "2026-07-01"}]}],
}


def new_property_payment(amount="60.00", reference="7"):
    """A payment for the fee of NEW_PROPERTY."""
    return {
        "property": "P9", "unit": "1", "year": 2026,
        "amount": amount, "received_on": "2026-05-01", "method": "check", "reference": reference,
    }


@override_settings(REGISTRY_TODAY=SEED_TODAY)
class SeedImportTests(TestCase):
    """The seed file loads once and only once."""

    def test_first_run_creates_everything(self):
        """3 properties, 11 units, 21 fees and 15 payments."""
        self.assertEqual(load_seed(), {
            "properties_created": 3, "units_created": 11, "fees_created": 21,
            "payments_created": 15, "payments_skipped": 0,
        })
        self.assertTrue(ledger_matches_balance_table())

    def test_second_run_creates_nothing(self):
        """Running it again skips all 15 payments and creates nothing new."""
        load_seed()
        self.assertEqual(load_seed(), {
            "properties_created": 0, "units_created": 0, "fees_created": 0,
            "payments_created": 0, "payments_skipped": 15,
        })
        self.assertEqual(Payment.objects.count(), 15)

    def test_seed_payments_have_no_user(self):
        """Payments loaded by the startup seed have no created_by."""
        load_seed()
        self.assertFalse(Payment.objects.exclude(created_by=None).exists())


@override_settings(REGISTRY_TODAY=SEED_TODAY)
class ImportRulesTests(TestCase):
    """An import is all-or-nothing, and reports every problem with its location."""

    def setUp(self):
        """Loads the seed, so imports run against existing data."""
        load_seed()
        self.user = make_user()

    def counts(self):
        """Row counts that must not change when an import fails."""
        return (Property.objects.count(), Fee.objects.count(), Payment.objects.count())

    def assert_refused(self, data, expected_locations):
        """The import fails with problems at exactly these locations, and nothing is saved."""
        before = self.counts()
        with self.assertRaises(ServiceValidationError) as refused:
            import_registry(data, user=self.user)
        self.assertEqual(set(refused.exception.fields), set(expected_locations))
        self.assertEqual(self.counts(), before)
        self.assertTrue(ledger_matches_balance_table())
        return refused.exception

    def test_a_good_file_is_imported_with_the_uploader(self):
        """New data is created, and the uploading user is saved on the new payment."""
        data = {"properties": [NEW_PROPERTY], "payments": [new_property_payment()]}
        counts = import_registry(data, user=self.user)
        self.assertEqual((counts["properties_created"], counts["payments_created"]), (1, 1))
        self.assertEqual(Payment.objects.get(fee__unit__property__code="P9").created_by, self.user)

    def test_uploading_the_same_file_twice_skips_the_payment(self):
        """The second upload creates nothing and skips the duplicate payment."""
        data = {"properties": [NEW_PROPERTY], "payments": [new_property_payment()]}
        import_registry(data, user=self.user)
        self.assertEqual(import_registry(data, user=self.user)["payments_skipped"], 1)
        self.assertEqual(Payment.objects.filter(fee__unit__property__code="P9").count(), 1)

    def test_a_bad_payment_saves_nothing_not_even_the_new_property(self):
        """A problem in the payments rolls back the properties created earlier in the same file."""
        data = {"properties": [NEW_PROPERTY], "payments": [
            new_property_payment(),
            {"property": "P404", "unit": "Z", "year": 2026, "amount": "10.00", "received_on": "2026-05-02", "method": "cash"},
        ]}
        refused = self.assert_refused(data, ["payments[1]"])
        self.assertEqual(refused.fields["payments[1]"], ["No fee found for property P404, unit Z, year 2026."])
        self.assertFalse(Property.objects.filter(code="P9").exists())

    def test_overpayment_inside_a_file_is_reported_at_its_location(self):
        """The second 60.00 on a 100.00 fee is refused with the amounts in the message."""
        data = {"properties": [NEW_PROPERTY], "payments": [new_property_payment("60.00", "1"), new_property_payment("60.00", "2")]}
        refused = self.assert_refused(data, ["payments[1].amount"])
        self.assertEqual(refused.fields["payments[1].amount"], ["Payment of 60.00 is more than the remaining balance of 40.00."])

    def test_format_problems_are_all_reported_with_locations(self):
        """Bad amount, method and date in one payment are listed together."""
        bad_payment = {"property": "P1", "unit": "1A", "year": 2026, "amount": "10.001", "received_on": "2099-01-01", "method": "wire"}
        refused = self.assert_refused({"properties": [], "payments": [bad_payment]}, [
            "payments[0].amount", "payments[0].received_on", "payments[0].method",
        ])
        self.assertIn("Nothing was imported", refused.message)

    def test_a_fee_that_conflicts_with_an_existing_one_is_refused(self):
        """An existing fee is never overwritten: a different amount is an error."""
        data = read_seed_data()
        data["payments"] = []
        data["properties"][0]["units"][0]["fees"][0]["amount"] = "999.00"
        self.assert_refused(data, ["properties[0].units[0].fees[0]"])

    def test_a_property_code_with_another_address_is_refused(self):
        """Property P1 already has an address, so a different one is a conflict."""
        data = copy.deepcopy(read_seed_data())
        data["payments"] = []
        data["properties"][0]["address"] = "Somewhere Else"
        self.assert_refused(data, ["properties[0].address"])

    def test_missing_or_wrong_shaped_data_is_refused(self):
        """No properties list, a list instead of an object, and a property without units."""
        self.assert_refused({"payments": []}, ["properties"])
        self.assert_refused([1, 2], ["file"])
        self.assert_refused({"properties": [{"id": "P5", "address": "5 Road", "units": []}]}, ["properties[0].units"])

    def test_file_level_problems(self):
        """Text that isn't JSON is refused, and a file over 1 MB is too large."""
        with self.assertRaises(ServiceValidationError) as refused:
            parse_registry_json(b"hello")
        self.assertEqual(refused.exception.fields, {"file": ["The file is not valid JSON."]})
        with self.assertRaises(PayloadTooLarge):
            parse_registry_json(b" " * (MAX_UPLOAD_BYTES + 1))


@override_settings(REGISTRY_TODAY=SEED_TODAY)
class CommandTests(TestCase):
    """The management commands."""

    def run_command(self, *args):
        """Runs a command and returns what it printed."""
        output = StringIO()
        call_command(*args, stdout=output)
        return output.getvalue()

    def test_seed_command_loads_and_is_safe_to_repeat(self):
        """The seed command prints the counts, and a second run creates nothing."""
        self.assertIn("payments_created=15", self.run_command("seed_registry"))
        self.assertIn("payments_created=0", self.run_command("seed_registry"))

    def test_seed_command_fails_clearly_for_a_missing_file(self):
        """A wrong path is a clear error, not a crash."""
        with self.assertRaises(CommandError):
            self.run_command("seed_registry", "--file", "/no/such/file.json")

    def test_demo_users_need_a_password(self):
        """Without DEMO_STAFF_PASSWORD no user is created."""
        with override_settings(DEMO_STAFF_PASSWORD=""):
            self.assertIn("no demo users created", self.run_command("seed_demo_users"))
        self.assertFalse(get_user_model().objects.filter(username="staff1").exists())

    def test_demo_users_are_created_once(self):
        """staff1 and staff2 are created, can sign in with the password, and are not created twice."""
        with override_settings(DEMO_STAFF_PASSWORD=DEMO_PASSWORD):
            self.assertIn("staff1, staff2", self.run_command("seed_demo_users"))
            self.assertIn("none (already exist)", self.run_command("seed_demo_users"))
        self.assertIsNotNone(authenticate(username="staff1", password=DEMO_PASSWORD))
