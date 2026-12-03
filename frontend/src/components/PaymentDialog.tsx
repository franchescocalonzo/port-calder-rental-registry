import { useEffect, useState, type FormEvent } from "react";

import { recordPayment } from "../api/endpoints";
import { ApiError, type FieldErrors } from "../api/request";
import { formatMoney } from "../lib/format";
import { PAYMENT_METHODS } from "../lib/paymentMethods";
import { paymentSchema } from "../schemas/payment";
import { parseForm } from "../schemas/parseForm";
import type { Fee } from "../types/api";
import { WakingUpNotice } from "./LoadingNotice";
import { Alert } from "./ui/Alert";
import { Button } from "./ui/Button";
import { Dialog } from "./ui/Dialog";
import { Field } from "./ui/Field";
import { Input, Select } from "./ui/Input";
import { Spinner } from "./ui/Spinner";

export interface PaymentTarget {
  fee: Fee;
  unitLabel: string;
}

const FIELD_ORDER = ["amount", "received_on", "method", "reference"] as const;
const FIELD_LABELS: Record<(typeof FIELD_ORDER)[number], string> = {
  amount: "Payment amount",
  received_on: "Date received",
  method: "Payment method",
  reference: "Reference",
};

interface PaymentDialogProps {
  /** The fee being paid, or null when the dialog is closed. */
  target: PaymentTarget | null;
  /** Today's date in the office time zone (from the server). It prefills the date and is the latest date allowed. */
  today: string;
  onClose: () => void;
  /** Called after the server saved the payment. */
  onSaved: () => void;
}

/** The "Record payment" modal for one annual fee. */
export function PaymentDialog({ target, today, onClose, onSaved }: PaymentDialogProps) {
  return (
    <Dialog open={target !== null} onClose={onClose} title="Record payment">
      {target && <PaymentForm key={target.fee.id} target={target} today={today} onCancel={onClose} onSaved={onSaved} />}
    </Dialog>
  );
}

/** The first error message of a field, or undefined when it has none. */
function firstMessageOf(errors: FieldErrors, fieldName: string): string | undefined {
  return errors[fieldName]?.[0];
}

interface PaymentFormProps {
  target: PaymentTarget;
  today: string;
  onCancel: () => void;
  onSaved: () => void;
}

/** The form. The Zod schema checks the format first, then the server checks everything and answers with field errors. */
function PaymentForm({ target, today, onCancel, onSaved }: PaymentFormProps) {
  const { fee, unitLabel } = target;
  const [values, setValues] = useState({ amount: "", received_on: today, method: "", reference: "" });
  const [errors, setErrors] = useState<FieldErrors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  // When errors appear, move the focus to the first field that has one, so a keyboard or screen reader user lands on it.
  useEffect(() => {
    const firstInvalidField = FIELD_ORDER.find((name) => errors[name]);
    if (firstInvalidField) {
      document.getElementById(`payment-${firstInvalidField}`)?.focus();
    }
  }, [errors]);

  /** Updates one field and keeps the other values. */
  function setValue(name: keyof typeof values, value: string) {
    setValues((previous) => ({ ...previous, [name]: value }));
  }

  /** Puts the whole remaining balance in the amount field and returns the focus to it. The balance is copied as text, never calculated. */
  function fillFullBalance() {
    setValue("amount", fee.balance);
    document.getElementById("payment-amount")?.focus();
  }

  /** Sends the payment, or shows what is wrong beside the right fields. */
  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);

    // 1. Format checks in the browser: instant feedback, no request sent.
    const parsed = parseForm(paymentSchema, values);
    if (!parsed.ok) {
      setErrors(parsed.errors);
      return;
    }

    // 2. The server is the authority: it checks everything again, including the balance.
    setErrors({});
    setSubmitting(true);
    try {
      await recordPayment(fee.id, parsed.data);
      onSaved();
    } catch (error) {
      if (error instanceof ApiError) {
        setErrors(error.fields);
        setFormError(error.fields.non_field_errors?.[0] ?? (Object.keys(error.fields).length === 0 ? error.message : null));
      } else {
        setFormError("Something went wrong. Please try again.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  const problemFields = FIELD_ORDER.filter((name) => errors[name]);
  // An error the server attaches to a field this form doesn't have is still shown, so it is never silent.
  const otherProblems = Object.entries(errors).filter(
    ([name]) => name !== "non_field_errors" && !(FIELD_ORDER as readonly string[]).includes(name),
  );

  return (
    <form onSubmit={handleSubmit} noValidate className="grid gap-4">
      <div className="rounded-lg border bg-muted/40 p-4">
        <p className="font-semibold">
          Unit {unitLabel} &middot; {fee.year} Fee
        </p>
        <div className="mt-1 flex items-baseline justify-between gap-3">
          <span className="text-sm text-muted-foreground">Remaining balance</span>
          <span className="text-lg font-semibold">{formatMoney(fee.balance)}</span>
        </div>
      </div>

      {(problemFields.length > 0 || otherProblems.length > 0 || formError) && (
        <Alert tone="error">
          <p className="font-medium">Please fix the following:</p>
          <ul className="mt-1 list-disc pl-5">
            {formError && <li>{formError}</li>}
            {problemFields.map((name) => (
              <li key={name}>
                {FIELD_LABELS[name]}: {firstMessageOf(errors, name)}
              </li>
            ))}
            {otherProblems.map(([name, messages]) => (
              <li key={name}>{messages[0]}</li>
            ))}
          </ul>
        </Alert>
      )}

      <Field id="payment-amount" label="Payment amount" error={firstMessageOf(errors, "amount")}>
        {(control) => (
          <div className="flex gap-2">
            <div className="relative flex-1">
              <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground" aria-hidden="true">
                $
              </span>
              <Input
                {...control}
                data-autofocus
                className="pl-7"
                value={values.amount}
                onChange={(event) => setValue("amount", event.target.value)}
                inputMode="decimal"
                placeholder="0.00"
                autoComplete="off"
              />
            </div>
            {/* One click fills in the whole remaining balance. It is still a normal, editable amount. */}
            <Button variant="outline" aria-label={`Full amount, ${formatMoney(fee.balance)}`} onClick={() => fillFullBalance()}>
              Full amount
            </Button>
          </div>
        )}
      </Field>

      <Field id="payment-received_on" label="Date received" error={firstMessageOf(errors, "received_on")}>
        {(control) => (
          <Input {...control} type="date" max={today} value={values.received_on} onChange={(event) => setValue("received_on", event.target.value)} />
        )}
      </Field>

      <Field id="payment-method" label="Payment method" error={firstMessageOf(errors, "method")}>
        {(control) => (
          <Select {...control} value={values.method} onChange={(event) => setValue("method", event.target.value)}>
            <option value="">Select a method</option>
            {PAYMENT_METHODS.map((method) => (
              <option key={method.value} value={method.value}>
                {method.label}
              </option>
            ))}
          </Select>
        )}
      </Field>

      <Field id="payment-reference" label="Reference" optional error={firstMessageOf(errors, "reference")}>
        {(control) => (
          <Input
            {...control}
            value={values.reference}
            onChange={(event) => setValue("reference", event.target.value)}
            placeholder="Enter reference"
            autoComplete="off"
          />
        )}
      </Field>

      <WakingUpNotice active={submitting} />

      <div className="flex flex-col-reverse gap-2 border-t pt-4 sm:flex-row sm:justify-end">
        <Button variant="outline" onClick={onCancel}>
          Cancel
        </Button>
        <Button type="submit" disabled={submitting}>
          {submitting && <Spinner />}
          {submitting ? "Saving..." : "Save payment"}
        </Button>
      </div>
    </form>
  );
}
