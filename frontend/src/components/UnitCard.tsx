import { Fragment, useId, useState } from "react";

import { cn } from "../lib/cn";
import { formatDate, formatMoney, formatMoneyShort, formatYearCoverage, isZeroMoney, pluralize } from "../lib/format";
import { paymentMethodLabel } from "../lib/paymentMethods";
import type { Fee, Payment, Unit } from "../types/api";
import { StatusBadge } from "./StatusBadge";
import { Button } from "./ui/Button";
import { ChevronDownIcon, PlusIcon } from "./ui/icons";

interface UnitCardProps {
  unit: Unit;
  open: boolean;
  onToggle: () => void;
  onRecordPayment: (fee: Fee) => void;
}

interface PaymentRow {
  payment: Payment;
  year: number;
}

/** All of a unit's payments in one list, oldest first, each with the year of the fee it belongs to. */
function collectPaymentRows(unit: Unit): PaymentRow[] {
  const rows = unit.fees.flatMap((fee) => fee.payments.map((payment) => ({ payment, year: fee.year })));
  return rows.sort((a, b) => a.payment.received_on.localeCompare(b.payment.received_on) || a.payment.id - b.payment.id);
}

/** Who entered a payment: the username, or a note for payments loaded from the seed file. */
function recordedByText(payment: Payment): string {
  return payment.created_by ? `Recorded by ${payment.created_by}` : "From the seed file";
}

const HEADING_CELL = "py-2 pr-3 text-left font-semibold";

/** The "Annual fee breakdown" table: one row per year, with a Record payment button under a year that still owes. */
function FeeBreakdown({ unit, onRecordPayment }: Pick<UnitCardProps, "unit" | "onRecordPayment">) {
  return (
    <>
      <h4 className="text-lg font-semibold">Annual fee breakdown</h4>
      {unit.fees.length === 0 ? (
        <p className="text-sm text-muted-foreground">This unit has no annual fees yet.</p>
      ) : (
        <table className="w-full text-sm">
          <caption className="sr-only">Annual fee breakdown for unit {unit.label}</caption>
          <thead>
            <tr className="border-b">
              <th scope="col" className={HEADING_CELL}>
                Year
              </th>
              <th scope="col" className={cn(HEADING_CELL, "hidden sm:table-cell")}>
                Due date
              </th>
              <th scope="col" className={HEADING_CELL}>
                Fee
              </th>
              <th scope="col" className={HEADING_CELL}>
                Paid
              </th>
              <th scope="col" className={HEADING_CELL}>
                Balance
              </th>
              <th scope="col" className={cn(HEADING_CELL, "hidden sm:table-cell")}>
                Status
              </th>
            </tr>
          </thead>
          <tbody>
            {unit.fees.map((fee) => {
              const owes = !isZeroMoney(fee.balance);
              return (
                <Fragment key={fee.id}>
                  <tr className={cn(!owes && "border-b")}>
                    <th scope="row" className="py-3 pr-3 text-left align-top text-base font-normal">
                      {fee.year}
                      {/* On a phone the due date and the status sit under the year, to save width. */}
                      <span className="mt-0.5 block text-xs text-muted-foreground sm:hidden">Due {formatDate(fee.due_date)}</span>
                      <span className="mt-1 block sm:hidden">
                        <StatusBadge status={fee.status} />
                      </span>
                    </th>
                    <td className="hidden py-3 pr-3 align-top sm:table-cell">{formatDate(fee.due_date)}</td>
                    <td className="py-3 pr-3 align-top">{formatMoneyShort(fee.amount)}</td>
                    <td className="py-3 pr-3 align-top">{formatMoneyShort(fee.amount_paid)}</td>
                    <td className="py-3 pr-3 align-top font-semibold">{formatMoneyShort(fee.balance)}</td>
                    <td className="hidden py-3 align-top sm:table-cell">
                      <StatusBadge status={fee.status} />
                    </td>
                  </tr>
                  {owes && (
                    <tr className="border-b">
                      <td colSpan={6} className="pb-3 text-right">
                        <Button
                          variant="ghost"
                          aria-haspopup="dialog"
                          aria-label={`Record payment for unit ${unit.label}, ${fee.year}`}
                          className="border border-info/30 bg-info/10 text-info hover:bg-info/15"
                          onClick={() => onRecordPayment(fee)}
                        >
                          Record payment <PlusIcon width={16} height={16} />
                        </Button>
                      </td>
                    </tr>
                  )}
                </Fragment>
              );
            })}
          </tbody>
        </table>
      )}
    </>
  );
}

/** The "Payment history" table: every payment of the unit, with the year of the fee it belongs to. */
function PaymentHistory({ unit, id }: { unit: Unit; id: string }) {
  const rows = collectPaymentRows(unit);
  return (
    <section id={id} className="grid gap-3 border-t px-4 py-5 sm:px-5">
      <div className="flex items-center justify-between gap-3">
        <h4 className="text-lg font-semibold">Payment history</h4>
        <span className="rounded-full bg-muted px-3 py-1 text-sm font-medium">{pluralize(rows.length, "payment")}</span>
      </div>
      {rows.length === 0 ? (
        <p className="text-sm text-muted-foreground">No payments yet.</p>
      ) : (
        <table className="w-full text-sm">
          <caption className="sr-only">Payment history for unit {unit.label}</caption>
          <thead>
            <tr className="border-b">
              <th scope="col" className={HEADING_CELL}>
                Date
              </th>
              <th scope="col" className={HEADING_CELL}>
                Year
              </th>
              <th scope="col" className={HEADING_CELL}>
                Method
              </th>
              <th scope="col" className="py-2 pl-3 text-right font-semibold">
                Amount
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map(({ payment, year }) => (
              <tr key={payment.id} className="border-b last:border-b-0">
                <th scope="row" className="py-3 pr-3 text-left align-top font-normal">
                  <span className="block">{formatDate(payment.received_on)}</span>
                  <span className="block text-xs text-muted-foreground">{recordedByText(payment)}</span>
                </th>
                <td className="py-3 pr-3 align-top">{year}</td>
                <td className="py-3 pr-3 align-top">
                  <span className="block">{paymentMethodLabel(payment.method)}</span>
                  {payment.reference && <span className="block text-xs text-muted-foreground">Ref. {payment.reference}</span>}
                </td>
                <td className="py-3 pl-3 text-right align-top font-semibold">{formatMoneyShort(payment.amount)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <p className="text-sm text-muted-foreground">Each payment belongs to its corresponding annual fee.</p>
    </section>
  );
}

/**
 * One unit as a single panel: a header (name, status, year coverage, total outstanding) that opens the
 * annual fee breakdown, and a "View payment history" button that opens the payments. The header is a
 * button (aria-expanded), so it works from the keyboard and tells a screen reader whether the unit is open.
 */
export function UnitCard({ unit, open, onToggle, onRecordPayment }: UnitCardProps) {
  const panelId = useId();
  const historyId = useId();
  const [historyOpen, setHistoryOpen] = useState(false);
  return (
    <li className={cn("rounded-xl border", open && "border-info ring-1 ring-info/40")}>
      <h3>
        <button
          type="button"
          aria-expanded={open}
          aria-controls={panelId}
          onClick={onToggle}
          className="grid w-full gap-1 rounded-xl p-4 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring sm:px-5"
        >
          <span className="flex items-start justify-between gap-3">
            <span className="text-lg font-semibold">Unit {unit.label}</span>
            {unit.status && <StatusBadge status={unit.status} />}
          </span>
          <span className="text-sm text-muted-foreground">Year coverage: {formatYearCoverage(unit.fees.map((fee) => fee.year))}</span>
          <span className="text-muted-foreground">{pluralize(unit.fees.length, "annual fee")} &middot; Total outstanding</span>
          <span className="text-3xl font-semibold">{formatMoney(unit.outstanding_balance)}</span>
        </button>
      </h3>
      <div id={panelId} hidden={!open}>
        <section className="grid gap-3 border-t px-4 py-5 sm:px-5">
          <FeeBreakdown unit={unit} onRecordPayment={onRecordPayment} />
          <div className="flex justify-end">
            <Button
              variant="ghost"
              aria-expanded={historyOpen}
              aria-controls={historyId}
              onClick={() => setHistoryOpen((previous) => !previous)}
            >
              {historyOpen ? "Hide payment history" : "View payment history"}
              <ChevronDownIcon width={16} height={16} className={cn("transition-transform", historyOpen && "rotate-180")} />
            </Button>
          </div>
        </section>
        {historyOpen && <PaymentHistory unit={unit} id={historyId} />}
      </div>
    </li>
  );
}
