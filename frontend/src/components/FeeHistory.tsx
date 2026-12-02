import { formatMoney } from "../lib/format";
import { paymentMethodLabel } from "../lib/paymentMethods";
import type { Payment } from "../types/api";

/** Who entered a payment: the username, or a note for payments loaded from the seed file. */
function enteredByText(payment: Payment): string {
  return payment.created_by ? `entered by ${payment.created_by}` : "loaded from the seed file";
}

/** A fee's payment history, newest first (the API already sends it in that order). */
export function FeeHistory({ id, payments }: { id: string; payments: Payment[] }) {
  if (payments.length === 0) {
    return (
      <p id={id} className="text-sm text-muted-foreground">
        No payments yet.
      </p>
    );
  }
  return (
    <ul id={id} className="grid gap-1 text-sm">
      {payments.map((payment) => (
        <li key={payment.id} className="flex flex-wrap gap-x-3 gap-y-0.5">
          <span>{payment.received_on}</span>
          <span>{paymentMethodLabel(payment.method)}</span>
          {payment.reference && <span>Ref. {payment.reference}</span>}
          <span className="font-medium">{formatMoney(payment.amount)}</span>
          <span className="text-muted-foreground">{enteredByText(payment)}</span>
        </li>
      ))}
    </ul>
  );
}
