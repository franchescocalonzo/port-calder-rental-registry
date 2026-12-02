"""Balance math, fee status, "today" in the office time zone, and property totals."""
from datetime import date, datetime, timezone
from decimal import Decimal
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.test import SimpleTestCase, TestCase, override_settings

from registry.models import Fee, FeeBalance, Payment
from registry.services.balances import (
    FeeStatus,
    calculate_status,
    current_date,
    describe_fee_totals,
    list_properties_with_totals,
    overdue_condition,
    property_status,
    summarize_unit,
)
from registry.services.payments import record_payment
from registry.tests.helpers import (
    SEED_TODAY,
    VALID_PAYMENT,
    ledger_matches_balance_table,
    load_seed,
    make_fee,
    make_user,
)

DUE_DATE = date(2026, 7, 1)
FEE_AMOUNT = Decimal("250.00")


class StatusTests(SimpleTestCase):
    """The four statuses and the order they are decided in."""

    def status(self, amount_paid, today):
        """Status of a 250.00 fee due on 2026-07-01."""
        return calculate_status(FEE_AMOUNT, Decimal(amount_paid), DUE_DATE, today)

    def test_fully_paid_is_paid(self):
        """Nothing left to pay means paid."""
        self.assertEqual(self.status("250.00", date(2026, 6, 1)), FeeStatus.PAID)

    def test_paid_stays_paid_after_the_due_date(self):
        """A fee paid in full is never overdue."""
        self.assertEqual(self.status("250.00", date(2026, 12, 1)), FeeStatus.PAID)

    def test_some_paid_before_due_date_is_partly_paid(self):
        """Part paid and not yet due is partly paid."""
        self.assertEqual(self.status("100.00", date(2026, 6, 1)), FeeStatus.PARTLY_PAID)

    def test_nothing_paid_before_due_date_is_unpaid(self):
        """Nothing paid and not yet due is unpaid."""
        self.assertEqual(self.status("0.00", date(2026, 6, 1)), FeeStatus.UNPAID)

    def test_nothing_paid_after_due_date_is_overdue(self):
        """Nothing paid after the due date is overdue."""
        self.assertEqual(self.status("0.00", date(2026, 7, 2)), FeeStatus.OVERDUE)

    def test_overdue_wins_over_partly_paid(self):
        """Part paid after the due date is overdue, not partly paid."""
        self.assertEqual(self.status("100.00", date(2026, 7, 2)), FeeStatus.OVERDUE)

    def test_not_overdue_on_the_due_date_itself(self):
        """On the due date the fee is still unpaid, not overdue."""
        self.assertEqual(self.status("0.00", DUE_DATE), FeeStatus.UNPAID)

    def test_overdue_the_day_after_the_due_date(self):
        """The day after the due date it becomes overdue."""
        self.assertEqual(self.status("0.00", date(2026, 7, 2)), FeeStatus.OVERDUE)

    def test_totals_report_paid_balance_and_status_together(self):
        """describe_fee_totals gives amount paid, balance and status in one go."""
        totals = describe_fee_totals(FEE_AMOUNT, Decimal("100.00"), DUE_DATE, date(2026, 6, 1))
        self.assertEqual((totals.amount_paid, totals.balance, totals.status), (Decimal("100.00"), Decimal("150.00"), FeeStatus.PARTLY_PAID))


@override_settings(REGISTRY_TODAY=SEED_TODAY)
class BalanceMathTests(TestCase):
    """Money adds up exactly."""

    def test_split_payments_add_up_exactly(self):
        """30.04 + 70.07 + 149.89 is exactly 250.00, so the fee is paid (the seed's float trap)."""
        user = make_user()
        fee = make_fee("250.00")
        for amount in ("30.04", "70.07", "149.89"):
            record_payment(fee.id, {**VALID_PAYMENT, "amount": amount}, user)
        fee.balance.refresh_from_db()
        self.assertEqual(fee.balance.amount_paid, Decimal("250.00"))
        self.assertEqual(describe_fee_totals(fee.amount, fee.balance.amount_paid, fee.due_date, date(2026, 11, 20)).status, FeeStatus.PAID)

    def test_floats_would_have_failed(self):
        """The same sum with floats is off, which is why all money is Decimal."""
        self.assertNotEqual(30.04 + 70.07 + 149.89, 250.0)

    def test_partial_payment_leaves_the_right_balance(self):
        """A partial payment reduces the balance by exactly that amount."""
        fee = make_fee("250.00")
        record_payment(fee.id, {**VALID_PAYMENT, "amount": "100.00"}, make_user())
        fee.balance.refresh_from_db()
        self.assertEqual(fee.amount - fee.balance.amount_paid, Decimal("150.00"))

    def test_no_payments_leaves_the_full_balance(self):
        """A fee with no payments has paid nothing."""
        fee = make_fee("250.00")
        self.assertEqual(fee.balance.amount_paid, Decimal("0.00"))


class UnitSummaryTests(SimpleTestCase):
    """One of the four statuses for a unit, summed up from its fees."""

    def totals(self, *amounts_paid):
        """Totals of 250.00 fees (due 2026-07-01) with the given amounts paid, as of 2026-11-20."""
        return [describe_fee_totals(FEE_AMOUNT, Decimal(paid), DUE_DATE, date(2026, 11, 20)) for paid in amounts_paid]

    def test_a_unit_without_fees(self):
        """No fees: no status at all, nothing owed."""
        self.assertEqual(summarize_unit([]), (Decimal("0.00"), None))

    def test_everything_paid(self):
        """All fees paid: paid."""
        self.assertEqual(summarize_unit(self.totals("250.00", "250.00")), (Decimal("0.00"), FeeStatus.PAID))

    def test_overdue_wins(self):
        """An overdue fee makes the unit overdue, and the balances are added up."""
        self.assertEqual(summarize_unit(self.totals("250.00", "100.00")), (Decimal("150.00"), FeeStatus.OVERDUE))

    def test_something_paid_and_something_owed_is_partly_paid(self):
        """One fee paid and a later fee not paid yet (and not due): the unit is partly paid."""
        paid = describe_fee_totals(Decimal("250.00"), Decimal("250.00"), DUE_DATE, date(2026, 11, 20))
        not_due = describe_fee_totals(Decimal("262.00"), Decimal("0.00"), date(2027, 7, 1), date(2026, 11, 20))
        self.assertEqual(summarize_unit([paid, not_due]), (Decimal("262.00"), FeeStatus.PARTLY_PAID))

    def test_nothing_paid_and_not_due_is_unpaid(self):
        """Nothing paid on any fee, and none overdue: the unit is unpaid."""
        not_due = describe_fee_totals(Decimal("262.00"), Decimal("0.00"), date(2027, 7, 1), date(2026, 11, 20))
        self.assertEqual(summarize_unit([not_due]), (Decimal("262.00"), FeeStatus.UNPAID))


class PropertyStatusTests(SimpleTestCase):
    """One of the four statuses for a whole property, from its totals."""

    def test_the_four_statuses_and_no_fees(self):
        """Overdue wins, then paid, then partly paid (something paid) or unpaid (nothing paid). No fees: no status."""
        self.assertEqual(property_status(Decimal("936.00"), Decimal("250.00"), Decimal("500.00"), 8), FeeStatus.OVERDUE)
        self.assertEqual(property_status(Decimal("0.00"), Decimal("0.00"), Decimal("512.00"), 2), FeeStatus.PAID)
        self.assertEqual(property_status(Decimal("262.00"), Decimal("0.00"), Decimal("250.00"), 2), FeeStatus.PARTLY_PAID)
        self.assertEqual(property_status(Decimal("524.00"), Decimal("0.00"), Decimal("0.00"), 2), FeeStatus.UNPAID)
        self.assertIsNone(property_status(Decimal("0.00"), Decimal("0.00"), Decimal("0.00"), 0))


class OfficeTimeZoneTests(SimpleTestCase):
    """"Today" is the date in the office time zone, and follows the setting."""

    def office_date_at(self, utc_moment, zone="America/New_York"):
        """current_date() at a given UTC moment, for a given office time zone."""
        with override_settings(TIME_ZONE=zone, REGISTRY_TODAY=""):
            with patch("django.utils.timezone.now", return_value=utc_moment):
                return current_date()

    def test_late_evening_in_new_york_is_still_the_previous_utc_day(self):
        """At 03:30 UTC on the 21st it is 22:30 on the 20th in New York."""
        moment = datetime(2026, 11, 21, 3, 30, tzinfo=timezone.utc)
        self.assertEqual(self.office_date_at(moment), date(2026, 11, 20))

    def test_the_date_flips_at_local_midnight(self):
        """One hour later (05:30 UTC) it is 00:30 on the 21st in New York."""
        moment = datetime(2026, 11, 21, 5, 30, tzinfo=timezone.utc)
        self.assertEqual(self.office_date_at(moment), date(2026, 11, 21))

    def test_the_same_moment_gives_another_date_in_another_zone(self):
        """Changing REGISTRY_TIME_ZONE changes the result with no code change."""
        moment = datetime(2026, 11, 21, 3, 30, tzinfo=timezone.utc)
        self.assertEqual(self.office_date_at(moment, "America/New_York"), date(2026, 11, 20))
        self.assertEqual(self.office_date_at(moment, "Pacific/Auckland"), date(2026, 11, 21))

    def test_overdue_starts_at_local_midnight_in_summer(self):
        """A fee due 1 July becomes overdue at 00:00 New York time (04:00 UTC) on 2 July."""
        before_midnight = datetime(2026, 7, 2, 3, 59, tzinfo=timezone.utc)
        after_midnight = datetime(2026, 7, 2, 4, 0, tzinfo=timezone.utc)
        self.assertEqual(calculate_status(FEE_AMOUNT, Decimal("0"), DUE_DATE, self.office_date_at(before_midnight)), FeeStatus.UNPAID)
        self.assertEqual(calculate_status(FEE_AMOUNT, Decimal("0"), DUE_DATE, self.office_date_at(after_midnight)), FeeStatus.OVERDUE)

    def test_the_day_the_clocks_go_back_is_handled(self):
        """On 1 Nov 2026 New York clocks go back, so that day has 25 hours. Dates still flip at local midnight."""
        moments_and_dates = [
            (datetime(2026, 11, 1, 3, 59, tzinfo=timezone.utc), date(2026, 10, 31)),  # 23:59 EDT
            (datetime(2026, 11, 1, 4, 0, tzinfo=timezone.utc), date(2026, 11, 1)),    # 00:00 EDT
            (datetime(2026, 11, 2, 4, 59, tzinfo=timezone.utc), date(2026, 11, 1)),   # 23:59 EST
            (datetime(2026, 11, 2, 5, 0, tzinfo=timezone.utc), date(2026, 11, 2)),    # 00:00 EST
        ]
        for moment, expected_date in moments_and_dates:
            with self.subTest(moment=moment.isoformat()):
                self.assertEqual(self.office_date_at(moment), expected_date)

    def test_the_fixed_date_override_wins(self):
        """REGISTRY_TODAY is a separate override that beats the clock."""
        with override_settings(REGISTRY_TODAY="2026-11-20"):
            self.assertEqual(current_date(), date(2026, 11, 20))


@override_settings(REGISTRY_TODAY=SEED_TODAY)
class PropertyTotalsTests(TestCase):
    """Totals for the seed data, and the SQL totals agree with the per-fee statuses."""

    def setUp(self):
        """Loads the seed file."""
        load_seed()

    def totals_by_code(self, today):
        """{property code: (units, outstanding, overdue)}."""
        return {
            p.code: (p.unit_count, p.outstanding_balance, p.overdue_balance)
            for p in list_properties_with_totals(today)
        }

    def test_seed_totals(self):
        """The three properties show 936.00, 780.00 and 1036.00 outstanding."""
        totals = self.totals_by_code(date(2026, 11, 20))
        self.assertEqual(totals["P1"], (4, Decimal("936.00"), Decimal("250.00")))
        self.assertEqual(totals["P2"], (3, Decimal("780.00"), Decimal("125.00")))
        self.assertEqual(totals["P3"], (4, Decimal("1036.00"), Decimal("250.00")))

    def test_exactly_three_seed_fees_are_overdue(self):
        """P1/2A, P2/A and P3/202 for 2026 are the overdue fees."""
        overdue = Fee.objects.filter(overdue_condition("", date(2026, 11, 20)))
        self.assertEqual(
            {(fee.unit.property.code, fee.unit.label, fee.year) for fee in overdue},
            {("P1", "2A", 2026), ("P2", "A", 2026), ("P3", "202", 2026)},
        )

    def test_seed_fee_statuses(self):
        """P1/1B 2026 is paid (three payments), and the 2027 fees are not overdue yet."""
        today = date(2026, 11, 20)
        status = lambda code, label, year: describe_fee_totals(  # noqa: E731
            *self.fee_figures(code, label, year), today
        ).status
        self.assertEqual(status("P1", "1B", 2026), FeeStatus.PAID)
        self.assertEqual(status("P1", "2B", 2027), FeeStatus.PARTLY_PAID)
        self.assertEqual(status("P2", "A", 2026), FeeStatus.OVERDUE)
        self.assertEqual(status("P1", "2A", 2027), FeeStatus.UNPAID)

    def fee_figures(self, code, label, year):
        """(amount, amount_paid, due_date) of one fee."""
        fee = Fee.objects.select_related("balance").get(unit__property__code=code, unit__label=label, year=year)
        return fee.amount, fee.balance.amount_paid, fee.due_date

    def test_sql_totals_match_the_status_of_each_fee(self):
        """On several dates, the database totals equal the totals worked out fee by fee."""
        for today in (date(2026, 6, 1), date(2026, 11, 20), date(2027, 7, 1), date(2027, 7, 2)):
            with self.subTest(today=today.isoformat()):
                for registry_property in list_properties_with_totals(today):
                    outstanding = overdue = Decimal("0.00")
                    for fee in Fee.objects.filter(unit__property=registry_property).select_related("balance"):
                        totals = describe_fee_totals(fee.amount, fee.balance.amount_paid, fee.due_date, today)
                        outstanding += totals.balance
                        if totals.status == FeeStatus.OVERDUE:
                            overdue += totals.balance
                    self.assertEqual(registry_property.outstanding_balance, outstanding)
                    self.assertEqual(registry_property.overdue_balance, overdue)

    def test_search_is_case_insensitive(self):
        """Searching 'OAK' finds 120 Oak Street."""
        found = [p.code for p in list_properties_with_totals(date(2026, 11, 20), "OAK")]
        self.assertEqual(found, ["P1"])


@override_settings(REGISTRY_TODAY=SEED_TODAY)
class BalanceTableTests(TestCase):
    """The balance table always equals the payments ledger."""

    def test_matches_after_seed_payment_and_rejected_payment(self):
        """After the seed, after a payment, and after a rejected payment."""
        load_seed()
        self.assertTrue(ledger_matches_balance_table())
        fee = Fee.objects.get(unit__property__code="P2", unit__label="C", year=2027)
        record_payment(fee.id, {**VALID_PAYMENT, "amount": "31.00"}, make_user())
        self.assertTrue(ledger_matches_balance_table())
        with self.assertRaises(Exception):
            record_payment(fee.id, {**VALID_PAYMENT, "amount": "9999.00"}, make_user("other"))
        self.assertTrue(ledger_matches_balance_table())

    def test_rebuild_repairs_a_corrupted_balance(self):
        """rebuild_balances finds a wrong row, reports it in a dry run, and fixes it."""
        load_seed()
        FeeBalance.objects.filter(fee__unit__property__code="P1").update(amount_paid=Decimal("1.00"))
        self.assertFalse(ledger_matches_balance_table())
        call_command("rebuild_balances", "--dry-run", stdout=StringIO())
        self.assertFalse(ledger_matches_balance_table())
        call_command("rebuild_balances", stdout=StringIO())
        self.assertTrue(ledger_matches_balance_table())
        self.assertEqual(Payment.objects.count(), 15)
