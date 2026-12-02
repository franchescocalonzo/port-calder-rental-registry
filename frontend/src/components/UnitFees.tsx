import { Fragment, useState } from "react";

import { formatMoney, isZeroMoney } from "../lib/format";
import type { Fee, Unit } from "../types/api";
import { FeeHistory } from "./FeeHistory";
import { StatusBadge } from "./StatusBadge";
import { Button } from "./ui/Button";
import { Card } from "./ui/Card";
import { Table, Td, Th } from "./ui/Table";

interface UnitFeesProps {
  unit: Unit;
  onRecordPayment: (fee: Fee, unitLabel: string) => void;
}

/** One unit with its fees: a table on large screens, stacked cards on phones. Same data, same text statuses. */
export function UnitFees({ unit, onRecordPayment }: UnitFeesProps) {
  const [openHistoryIds, setOpenHistoryIds] = useState<number[]>([]);

  /** Opens or closes the payment history of one fee. */
  function toggleHistory(feeId: number) {
    setOpenHistoryIds((previous) => (previous.includes(feeId) ? previous.filter((id) => id !== feeId) : [...previous, feeId]));
  }

  /**
   * The two buttons of a fee: record a payment (only while something is owed) and show the history.
   * `layout` keeps the history element ids unique, because the table and the phone cards both exist in the page.
   */
  function renderActions(fee: Fee, layout: "table" | "cards") {
    const historyId = `${layout}-history-${fee.id}`;
    const isOpen = openHistoryIds.includes(fee.id);
    return (
      <div className="flex flex-wrap gap-2">
        {!isZeroMoney(fee.balance) && (
          <Button onClick={() => onRecordPayment(fee, unit.label)} aria-label={`Record payment for unit ${unit.label}, ${fee.year}`}>
            Record payment
          </Button>
        )}
        <Button variant="outline" aria-expanded={isOpen} aria-controls={historyId} onClick={() => toggleHistory(fee.id)}>
          Payment history ({fee.payments.length})
        </Button>
      </div>
    );
  }

  return (
    <Card className="p-4 sm:p-5">
      <h2 className="mb-3 text-lg font-semibold">Unit {unit.label}</h2>

      {/* Large screens: a table */}
      <div className="hidden md:block">
        <Table>
          <caption className="sr-only">Fees for unit {unit.label}</caption>
          <thead>
            <tr className="border-b">
              <Th scope="col">Year</Th>
              <Th scope="col">Amount</Th>
              <Th scope="col">Due date</Th>
              <Th scope="col">Paid</Th>
              <Th scope="col">Balance</Th>
              <Th scope="col">Status</Th>
              <Th scope="col">Actions</Th>
            </tr>
          </thead>
          <tbody>
            {unit.fees.map((fee) => (
              <Fragment key={fee.id}>
                <tr className="border-b last:border-b-0">
                  <Th scope="row" className="font-medium text-foreground">
                    {fee.year}
                  </Th>
                  <Td>{formatMoney(fee.amount)}</Td>
                  <Td>{fee.due_date}</Td>
                  <Td>{formatMoney(fee.amount_paid)}</Td>
                  <Td>{formatMoney(fee.balance)}</Td>
                  <Td>
                    <StatusBadge status={fee.status} />
                  </Td>
                  <Td>{renderActions(fee, "table")}</Td>
                </tr>
                {openHistoryIds.includes(fee.id) && (
                  <tr className="border-b bg-muted/40 last:border-b-0">
                    <Td colSpan={7}>
                      <FeeHistory id={`table-history-${fee.id}`} payments={fee.payments} />
                    </Td>
                  </tr>
                )}
              </Fragment>
            ))}
          </tbody>
        </Table>
      </div>

      {/* Phones: one card per fee */}
      <div className="grid gap-3 md:hidden">
        {unit.fees.map((fee) => (
          <div key={fee.id} className="grid gap-3 rounded-lg border p-3">
            <div className="flex items-center justify-between gap-2">
              <h3 className="font-semibold">{fee.year}</h3>
              <StatusBadge status={fee.status} />
            </div>
            <dl className="grid grid-cols-2 gap-x-3 gap-y-1 text-sm">
              <dt className="text-muted-foreground">Amount</dt>
              <dd>{formatMoney(fee.amount)}</dd>
              <dt className="text-muted-foreground">Due date</dt>
              <dd>{fee.due_date}</dd>
              <dt className="text-muted-foreground">Paid</dt>
              <dd>{formatMoney(fee.amount_paid)}</dd>
              <dt className="text-muted-foreground">Balance</dt>
              <dd>{formatMoney(fee.balance)}</dd>
            </dl>
            {renderActions(fee, "cards")}
            {openHistoryIds.includes(fee.id) && <FeeHistory id={`cards-history-${fee.id}`} payments={fee.payments} />}
          </div>
        ))}
      </div>
    </Card>
  );
}
