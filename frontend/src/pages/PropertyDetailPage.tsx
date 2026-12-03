import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { getProperty } from "../api/endpoints";
import { AddUnitDialog } from "../components/AddUnitDialog";
import { ErrorNotice } from "../components/ErrorNotice";
import { LoadingNotice } from "../components/LoadingNotice";
import { PaymentDialog, type PaymentTarget } from "../components/PaymentDialog";
import { PropertyStatusPill } from "../components/StatusBadge";
import { UnitCard } from "../components/UnitCard";
import { Alert } from "../components/ui/Alert";
import { Card } from "../components/ui/Card";
import { PlusCircleIcon } from "../components/ui/icons";
import { Select } from "../components/ui/Input";
import { useDocumentTitle } from "../hooks/useDocumentTitle";
import { useResource } from "../hooks/useResource";
import { formatMoney, pluralize } from "../lib/format";
import { STATUS_LABELS, STATUS_VALUES } from "../lib/status";
import type { FeeStatus } from "../types/api";
import { NotFoundPage } from "./NotFoundPage";

type StatusFilter = FeeStatus | "all";

/** The property screen: each unit is a panel that expands to its annual fee breakdown and payment history. */
export function PropertyDetailPage() {
  const { id = "" } = useParams();
  const { data: property, error, loading, reload } = useResource((signal) => getProperty(id, signal), [id]);
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("all");
  const [openUnitId, setOpenUnitId] = useState<number | null>(null);
  const [paymentTarget, setPaymentTarget] = useState<PaymentTarget | null>(null);
  const [addUnitOpen, setAddUnitOpen] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  useDocumentTitle(property?.address ?? "Property");

  // A saved payment can remove the button that opened the dialog, so the focus goes to the confirmation message.
  useEffect(() => {
    if (message) {
      document.getElementById("property-message")?.focus();
    }
  }, [message]);

  if (error?.status === 404) {
    return <NotFoundPage message="Property not found." />;
  }

  /** Closes the payment modal, reloads the balances and tells the user the payment was saved. */
  function handlePaymentSaved() {
    setPaymentTarget(null);
    setMessage("Payment recorded. The balance and status are updated.");
    reload();
  }

  /** Closes the add-unit modal, reloads the units and opens the new one. */
  function handleUnitAdded(unitId: number, label: string) {
    setAddUnitOpen(false);
    setOpenUnitId(unitId);
    setMessage(`Unit ${label} added.`);
    reload();
  }

  // The filter uses the same status as the pill on each unit, so what you pick is what you see.
  const visibleUnits = property?.units.filter((unit) => statusFilter === "all" || unit.status === statusFilter) ?? [];

  return (
    <div className="grid gap-5">
      <nav aria-label="Breadcrumb" className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
        Property /{" "}
        <Link to="/" className="underline underline-offset-4 hover:text-foreground">
          Back to properties
        </Link>
      </nav>

      {error && <ErrorNotice error={error} />}
      {loading && !property && <LoadingNotice label="Loading property" />}

      {property && (
        <>
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h1 className="text-2xl font-semibold">{property.address}</h1>
              <p className="text-muted-foreground">{pluralize(property.units.length, "registered unit")}</p>
            </div>
            <PropertyStatusPill status={property.status} amount={formatMoney(property.outstanding_balance)} />
          </div>

          {message && (
            <Alert tone="success" id="property-message" tabIndex={-1} className="focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
              {message}
            </Alert>
          )}

          <Card className="p-4 sm:p-6">
            <div className="flex items-center justify-between gap-3">
              <h2 className="text-xl font-semibold">Units</h2>
              <button
                type="button"
                aria-haspopup="dialog"
                aria-label="Add unit"
                onClick={() => setAddUnitOpen(true)}
                className="inline-flex size-11 items-center justify-center rounded-full hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <PlusCircleIcon width={24} height={24} />
              </button>
            </div>

            <div className="mt-3 flex items-center justify-between gap-3 border-b pb-4">
              <div className="w-48">
                <label htmlFor="status-filter" className="sr-only">
                  Filter units by status
                </label>
                <Select id="status-filter" value={statusFilter} onChange={(event) => setStatusFilter(event.target.value as StatusFilter)}>
                  <option value="all">All statuses</option>
                  {STATUS_VALUES.map((status) => (
                    <option key={status} value={status}>
                      {STATUS_LABELS[status]}
                    </option>
                  ))}
                </Select>
              </div>
              <p className="text-sm text-muted-foreground" role="status">
                {pluralize(visibleUnits.length, "unit")}
              </p>
            </div>

            {visibleUnits.length === 0 ? (
              <p className="py-6">No units have this status.</p>
            ) : (
              <ul className="mt-4 grid gap-3">
                {visibleUnits.map((unit) => (
                  <UnitCard
                    key={unit.id}
                    unit={unit}
                    // One unit is open at a time: opening another closes the first.
                    open={openUnitId === unit.id}
                    onToggle={() => setOpenUnitId(openUnitId === unit.id ? null : unit.id)}
                    onRecordPayment={(fee) => {
                      setMessage(null);
                      setPaymentTarget({ fee, unitLabel: unit.label });
                    }}
                  />
                ))}
              </ul>
            )}
          </Card>

          <PaymentDialog target={paymentTarget} today={property.as_of} onClose={() => setPaymentTarget(null)} onSaved={handlePaymentSaved} />
          <AddUnitDialog propertyId={addUnitOpen ? property.id : null} onClose={() => setAddUnitOpen(false)} onAdded={(unit) => handleUnitAdded(unit.id, unit.label)} />
        </>
      )}
    </div>
  );
}
