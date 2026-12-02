import { useState } from "react";
import { Link, useParams } from "react-router-dom";

import { getProperty } from "../api/endpoints";
import { ErrorNotice } from "../components/ErrorNotice";
import { PaymentDialog, type PaymentTarget } from "../components/PaymentDialog";
import { Alert } from "../components/ui/Alert";
import { Field } from "../components/ui/Field";
import { Select } from "../components/ui/Input";
import { UnitFees } from "../components/UnitFees";
import { useDocumentTitle } from "../hooks/useDocumentTitle";
import { useResource } from "../hooks/useResource";
import { formatMoney } from "../lib/format";
import { STATUS_LABELS, STATUS_VALUES } from "../lib/status";
import type { FeeStatus } from "../types/api";
import { NotFoundPage } from "./NotFoundPage";

type StatusFilter = FeeStatus | "all";

/** The property screen: every unit with its fees, a status filter, payment history, and the payment dialog. */
export function PropertyDetailPage() {
  const { id = "" } = useParams();
  const { data: property, error, loading, reload } = useResource((signal) => getProperty(id, signal), [id]);
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("all");
  const [paymentTarget, setPaymentTarget] = useState<PaymentTarget | null>(null);
  const [savedMessage, setSavedMessage] = useState<string | null>(null);
  useDocumentTitle(property?.address ?? "Property");

  if (error?.status === 404) {
    return <NotFoundPage message="Property not found." />;
  }

  /** Closes the dialog, reloads the balances and tells the user the payment was saved. */
  function handlePaymentSaved() {
    setPaymentTarget(null);
    setSavedMessage("Payment recorded. The balance and status are updated.");
    reload();
  }

  // A unit is shown when any of its fees has the chosen status.
  const visibleUnits = property?.units.filter((unit) => statusFilter === "all" || unit.fees.some((fee) => fee.status === statusFilter)) ?? [];

  return (
    <div className="grid gap-5">
      <Link to="/" className="w-fit text-sm underline underline-offset-4">
        &larr; All properties
      </Link>

      {error && <ErrorNotice error={error} />}
      {loading && !property && <p role="status">Loading property...</p>}

      {property && (
        <>
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <h1 className="text-2xl font-semibold">{property.address}</h1>
              <p className="text-muted-foreground">
                Outstanding balance: <strong className="text-foreground">{formatMoney(property.outstanding_balance)}</strong>
              </p>
            </div>
            <div className="w-full sm:w-56">
              <Field id="status-filter" label="Show status">
                {(control) => (
                  <Select {...control} value={statusFilter} onChange={(event) => setStatusFilter(event.target.value as StatusFilter)}>
                    <option value="all">All</option>
                    {STATUS_VALUES.map((status) => (
                      <option key={status} value={status}>
                        {STATUS_LABELS[status]}
                      </option>
                    ))}
                  </Select>
                )}
              </Field>
            </div>
          </div>

          {savedMessage && <Alert tone="success">{savedMessage}</Alert>}
          {visibleUnits.length === 0 && <p role="status">No units have fees with this status.</p>}

          {visibleUnits.map((unit) => (
            <UnitFees
              key={unit.id}
              unit={unit}
              onRecordPayment={(fee, unitLabel) => {
                setSavedMessage(null);
                setPaymentTarget({ fee, unitLabel });
              }}
            />
          ))}
        </>
      )}

      <PaymentDialog target={paymentTarget} onClose={() => setPaymentTarget(null)} onSaved={handlePaymentSaved} />
    </div>
  );
}
