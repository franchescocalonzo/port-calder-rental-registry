"""Payment rules: what is accepted, what is refused, and what a refusal leaves behind."""
from decimal import Decimal

from django.test import TestCase, override_settings

from registry.exceptions import RecordNotFound, ServiceValidationError
from registry.models import Payment
from registry.services.balances import FeeStatus
from registry.services.payments import record_payment
from registry.tests.helpers import SEED_TODAY, VALID_PAYMENT, make_fee, make_user


@override_settings(REGISTRY_TODAY=SEED_TODAY)
class PaymentRuleTests(TestCase):
    """record_payment on a 250.00 fee, with today pinned to 2026-11-20."""

    def setUp(self):
        """A fee of 250.00 and a staff user."""
        self.user = make_user()
        self.fee = make_fee("250.00")

    def pay(self, **changes):
        """Records the valid payment with some fields changed."""
        return record_payment(self.fee.id, {**VALID_PAYMENT, **changes}, self.user)

    def amount_paid(self):
        """What the balance table says has been paid."""
        self.fee.balance.refresh_from_db()
        return self.fee.balance.amount_paid

    def assert_refused(self, expected_field, **changes):
        """The payment is refused on the given field and nothing is saved."""
        with self.assertRaises(ServiceValidationError) as refused:
            self.pay(**changes)
        self.assertIn(expected_field, refused.exception.fields)
        self.assertEqual(Payment.objects.count(), 0)
        self.assertEqual(self.amount_paid(), Decimal("0.00"))

    # --- amount ---

    def test_bad_amounts_are_refused(self):
        """Zero, negative, too many decimals, text, a boolean and a huge number are all refused."""
        for bad_amount in ("0", "-5", "1.005", "abc", "", None, True, "1e30"):
            with self.subTest(amount=bad_amount):
                self.assert_refused("amount", amount=bad_amount)

    def test_amount_messages_are_clear(self):
        """The messages say what is wrong."""
        messages = {}
        for bad_amount in ("0", "1.005", "abc"):
            with self.assertRaises(ServiceValidationError) as refused:
                self.pay(amount=bad_amount)
            messages[bad_amount] = refused.exception.fields["amount"][0]
        self.assertEqual(messages["0"], "Amount must be greater than zero.")
        self.assertEqual(messages["1.005"], "Amount can have at most 2 decimal places.")
        self.assertEqual(messages["abc"], "Enter a valid amount, for example 250.00.")

    def test_a_json_number_is_accepted(self):
        """12.5 sent as a number (not text) is read exactly as 12.50."""
        self.pay(amount=12.5)
        self.assertEqual(self.amount_paid(), Decimal("12.50"))

    # --- overpayment ---

    def test_a_payment_bigger_than_the_balance_is_refused(self):
        """Overpaying is refused with the amounts in the message."""
        with self.assertRaises(ServiceValidationError) as refused:
            self.pay(amount="300.00")
        self.assertEqual(
            refused.exception.fields["amount"],
            ["Payment of 300.00 is more than the remaining balance of 250.00."],
        )
        self.assertEqual(self.amount_paid(), Decimal("0.00"))

    def test_paying_the_exact_remainder_makes_the_fee_paid(self):
        """100.00 then the exact 150.00 left gives paid; one more cent is refused."""
        self.pay(amount="100.00")
        recorded = self.pay(amount="150.00")
        self.assertEqual(recorded.totals.status, FeeStatus.PAID)
        self.assertEqual(recorded.totals.balance, Decimal("0.00"))
        with self.assertRaises(ServiceValidationError):
            self.pay(amount="0.01")
        self.assertEqual(self.amount_paid(), Decimal("250.00"))

    # --- date received ---

    def test_bad_dates_are_refused(self):
        """Tomorrow, a wrongly formatted date, a compact date, empty and missing are refused."""
        for bad_date in ("2026-11-21", "2026-1-5", "20261101", "not a date", "", None):
            with self.subTest(received_on=bad_date):
                self.assert_refused("received_on", received_on=bad_date)

    def test_today_is_accepted(self):
        """A payment received today (in office time) is fine."""
        self.pay(received_on=SEED_TODAY)
        self.assertEqual(self.amount_paid(), Decimal("50.00"))

    # --- method and reference ---

    def test_bad_methods_are_refused(self):
        """Only check, cash and card are allowed."""
        for bad_method in ("bitcoin", "CHECK ", "", None, 5):
            with self.subTest(method=bad_method):
                self.assert_refused("method", method=bad_method)

    def test_every_allowed_method_is_accepted(self):
        """check, cash and card all work."""
        for method in ("check", "cash", "card"):
            self.pay(amount="10.00", method=method)
        self.assertEqual(self.amount_paid(), Decimal("30.00"))

    def test_reference_is_optional_trimmed_and_limited(self):
        """No reference, a padded reference, and a 50-character reference are fine; 51 is not."""
        self.assertEqual(self.pay(amount="1.00", reference=None).payment.reference, "")
        self.assertEqual(self.pay(amount="1.00", reference="  1043  ").payment.reference, "1043")
        self.assertEqual(len(self.pay(amount="1.00", reference="x" * 50).payment.reference), 50)
        with self.assertRaises(ServiceValidationError) as refused:
            self.pay(amount="1.00", reference="x" * 51)
        self.assertIn("reference", refused.exception.fields)
        with self.assertRaises(ServiceValidationError):
            self.pay(amount="1.00", reference=123)

    # --- missing fields and other rules ---

    def test_every_problem_is_reported_at_once(self):
        """An empty payment lists amount, date and method together."""
        with self.assertRaises(ServiceValidationError) as refused:
            record_payment(self.fee.id, {}, self.user)
        self.assertEqual(set(refused.exception.fields), {"amount", "received_on", "method"})

    def test_an_unknown_fee_is_not_found(self):
        """Paying a fee that does not exist raises RecordNotFound."""
        with self.assertRaises(RecordNotFound):
            record_payment(999999, VALID_PAYMENT, self.user)

    def test_the_signed_in_user_is_recorded(self):
        """created_by is the user passed in by the server."""
        recorded = self.pay()
        self.assertEqual(recorded.payment.created_by, self.user)

    def test_a_valid_payment_returns_the_new_totals(self):
        """The result carries amount paid, balance and status."""
        recorded = self.pay(amount="100.00")
        self.assertEqual(
            (recorded.totals.amount_paid, recorded.totals.balance, recorded.totals.status),
            (Decimal("100.00"), Decimal("150.00"), FeeStatus.OVERDUE),
        )
