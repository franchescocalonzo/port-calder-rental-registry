"""Adding a property or a unit from the UI, and the fee schedule new units are given."""
from datetime import date
from decimal import Decimal

from django.test import TestCase, override_settings

from registry.exceptions import ServiceValidationError
from registry.models import Fee, FeeBalance, Property, Unit
from registry.services.registration import current_fee_schedule, fee_schedule_for_new_unit, register_property
from registry.tests.helpers import SEED_TODAY, ledger_matches_balance_table, load_seed, make_fee
from registry.tests.test_api import ApiTestCase

NEW_PROPERTY = {"address": "9 New Road", "units": ["1A", "1B"]}


class FeeScheduleTests(ApiTestCase):
    """The schedule is what the registry already charges."""

    def test_the_schedule_is_the_usual_fee_of_each_year(self):
        """The seed charges 250.00 for 2026 and 262.00 for 2027, all due on 1 July."""
        schedule = current_fee_schedule()
        self.assertEqual(
            [(t.year, t.amount, t.due_date) for t in schedule],
            [(2026, Decimal("250.00"), date(2026, 7, 1)), (2027, Decimal("262.00"), date(2027, 7, 1))],
        )

    def test_a_new_unit_is_only_charged_fees_that_are_still_ahead(self):
        """On the pinned date (2026-11-20) the 2026 fee is already due, so only 2027 is charged."""
        self.assertEqual([t.year for t in fee_schedule_for_new_unit(date(2026, 11, 20))], [2027])

    def test_a_fee_due_today_is_still_ahead_and_one_due_yesterday_is_not(self):
        """Due on the day: charged. The day after: not charged."""
        self.assertEqual([t.year for t in fee_schedule_for_new_unit(date(2027, 7, 1))], [2027])
        self.assertEqual(fee_schedule_for_new_unit(date(2027, 7, 2)), [])

    def test_an_odd_fee_does_not_change_the_usual_one(self):
        """One unit with a different 2026 amount does not become the schedule: the most used amount wins."""
        make_fee("999.00", due_date=date(2026, 7, 1), year=2026)
        self.assertEqual(current_fee_schedule()[0].amount, Decimal("250.00"))


@override_settings(REGISTRY_TODAY=SEED_TODAY)
class EmptyRegistryTests(TestCase):
    """With nothing charged yet, there is nothing to copy."""

    def test_a_property_in_an_empty_registry_gets_no_fees(self):
        """The first property has units but no fees."""
        registry_property = register_property({"address": "1 First Street", "units": ["A"]})
        self.assertEqual(registry_property.code, "P1")
        self.assertEqual(Fee.objects.count(), 0)


class AddPropertyTests(ApiTestCase):
    """POST /api/properties/."""

    def create(self, data=None, client=None):
        """Posts a new property."""
        body = NEW_PROPERTY if data is None else data
        return (client or self.client1).post("/api/properties/", body, format="json")

    def test_a_new_property_gets_a_code_units_and_only_the_fees_still_ahead(self):
        """201 with the list row; every unit gets the 2027 fee at the usual amount, not the 2026 fee already due."""
        response = self.create()
        self.assertEqual(response.status_code, 201)
        body = response.json()
        self.assertEqual((body["code"], body["address"], body["unit_count"]), ("P4", "9 New Road", 2))
        # 2 units x 262.00. The 2026 fee was already due before the property existed, so nothing is overdue.
        self.assertEqual((body["outstanding_balance"], body["overdue_balance"]), ("524.00", "0.00"))
        fees = Fee.objects.filter(unit__property__code="P4").select_related("balance")
        self.assertEqual(
            sorted((f.year, f.amount, f.due_date) for f in fees),
            [(2027, Decimal("262.00"), date(2027, 7, 1))] * 2,
        )
        self.assertTrue(all(f.balance.amount_paid == 0 for f in fees))
        self.assertTrue(ledger_matches_balance_table())

    def test_codes_keep_counting(self):
        """The next property after P4 is P5."""
        self.create()
        self.assertEqual(self.create({"address": "10 Other Road", "units": ["A"]}).json()["code"], "P5")

    def test_the_new_property_shows_up_in_the_list_and_the_detail(self):
        """The list and the property screen both know about it, with the units in order."""
        new_id = self.create().json()["id"]
        self.assertEqual(self.client1.get("/api/properties/").json()["count"], 4)
        detail = self.client1.get(f"/api/properties/{new_id}/").json()
        self.assertEqual([unit["label"] for unit in detail["units"]], ["1A", "1B"])
        self.assertEqual([fee["year"] for fee in detail["units"][0]["fees"]], [2027])

    def test_bad_input_is_refused_with_a_message_per_field_and_nothing_is_saved(self):
        """Empty address, no units, a blank, a repeated and a too long label, and an address already used."""
        cases = {
            "empty address": ({"address": "  ", "units": ["1A"]}, ["address"]),
            "no units": ({"address": "5 Road", "units": []}, ["units"]),
            "units is not a list": ({"address": "5 Road", "units": "1A"}, ["units"]),
            "blank label": ({"address": "5 Road", "units": ["1A", " "]}, ["units[1]"]),
            "repeated label": ({"address": "5 Road", "units": ["1A", "1a"]}, ["units[1]"]),
            "too long label": ({"address": "5 Road", "units": ["x" * 21]}, ["units[0]"]),
            "address already used": ({"address": "120 oak STREET", "units": ["1A"]}, ["address"]),
            "everything wrong": ({}, ["address", "units"]),
        }
        for name, (data, expected_fields) in cases.items():
            with self.subTest(case=name):
                before = (Property.objects.count(), Unit.objects.count(), Fee.objects.count())
                response = self.create(data)
                error = self.assert_error(response, 400, "validation_error")
                self.assertEqual(sorted(error["fields"]), sorted(expected_fields))
                self.assertEqual(before, (Property.objects.count(), Unit.objects.count(), Fee.objects.count()))

    def test_messages_are_clear(self):
        """The messages say what to do."""
        fields = self.create({"address": "120 Oak Street", "units": []}).json()["error"]["fields"]
        self.assertEqual(fields["address"], ["A property with this address already exists."])
        self.assertEqual(fields["units"], ["Add at least one unit."])

    def test_a_body_that_is_not_an_object_is_refused(self):
        """A list instead of an object is a clear 400."""
        self.assert_error(self.create([1, 2]), 400, "validation_error")

    def test_the_service_raises_for_bad_input(self):
        """The same rules apply when the service is called directly."""
        with self.assertRaises(ServiceValidationError):
            register_property({"address": "", "units": []})


class AddUnitTests(ApiTestCase):
    """POST /api/properties/{id}/units/."""

    def setUp(self):
        """Seed data, and the id of 120 Oak Street."""
        super().setUp()
        self.property_id = Property.objects.get(code="P1").id
        self.url = f"/api/properties/{self.property_id}/units/"

    def test_a_new_unit_is_added_with_only_the_fees_still_ahead(self):
        """201, and the unit shows as unpaid (its 2027 fee is not due yet; the 2026 fee is not charged)."""
        response = self.client1.post(self.url, {"label": "3A"}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual((response.json()["label"], response.json()["fees_created"]), ("3A", 1))
        detail = self.client1.get(f"/api/properties/{self.property_id}/").json()
        unit = next(u for u in detail["units"] if u["label"] == "3A")
        self.assertEqual((unit["status"], unit["outstanding_balance"], len(unit["fees"])), ("unpaid", "262.00", 1))
        self.assertEqual(detail["outstanding_balance"], "1198.00")
        self.assertTrue(ledger_matches_balance_table())
        self.assertEqual(FeeBalance.objects.filter(fee__unit__label="3A").count(), 1)

    def test_a_label_already_in_the_property_is_refused_ignoring_case(self):
        """Unit 1A exists, so 1a is a duplicate. The same label in another property is fine."""
        error = self.assert_error(self.client1.post(self.url, {"label": "1a"}, format="json"), 400, "validation_error")
        self.assertEqual(error["fields"], {"label": ["Unit 1a already exists in this property."]})
        other_property_id = Property.objects.get(code="P2").id
        response = self.client1.post(f"/api/properties/{other_property_id}/units/", {"label": "1A"}, format="json")
        self.assertEqual(response.status_code, 201)

    def test_bad_labels_and_unknown_properties(self):
        """A blank or too long label is a 400, and an unknown property is a 404."""
        for bad_label in ("", "  ", "x" * 21, None):
            with self.subTest(label=bad_label):
                response = self.client1.post(self.url, {"label": bad_label}, format="json")
                self.assertIn("label", self.assert_error(response, 400, "validation_error")["fields"])
        self.assert_error(self.client1.post("/api/properties/99999/units/", {"label": "A"}, format="json"), 404, "not_found")
