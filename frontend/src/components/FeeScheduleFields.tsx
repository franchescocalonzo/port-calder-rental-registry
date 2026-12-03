import { useState } from "react";

import type { FieldErrors } from "../api/request";
import { useFocusTarget } from "../hooks/useFocusTarget";
import { cn } from "../lib/cn";
import type { FeeRowValues } from "../schemas/fees";
import { LoadingNotice } from "./LoadingNotice";
import { Button } from "./ui/Button";
import { Field } from "./ui/Field";
import { Input } from "./ui/Input";
import { PlusIcon, TrashIcon } from "./ui/icons";

/** The three columns of a fee row (year applicable, amount, due date), shared by the titles and the fields. */
const ROW_COLUMNS = "sm:grid-cols-[8rem_1fr_1fr]";

interface FeeScheduleFieldsProps {
  /** Starts every element id, so two forms on a page never share ids. */
  idPrefix: string;
  /** What these fees apply to, for the hint: "every unit of this property" or "this unit". */
  appliesTo: string;
  rows: FeeRowValues[];
  onChange: (rows: FeeRowValues[]) => void;
  errors: FieldErrors;
  /** Today's date in the office time zone, to warn about due dates that have already passed. */
  asOf: string | null;
  loading: boolean;
  loadFailed: boolean;
}

/** The id of the control of one fee row field, used to move focus to the first error. */
export function feeFieldId(idPrefix: string, index: number, field: keyof FeeRowValues): string {
  return `${idPrefix}-fee-${index}-${field}`;
}

/** The "Annual fees" section: one row per fee year (year applicable, amount, due date) that is added to the new unit(s). */
export function FeeScheduleFields({ idPrefix, appliesTo, rows, onChange, errors, asOf, loading, loadFailed }: FeeScheduleFieldsProps) {
  const focusLater = useFocusTarget();
  // Said out loud by screen readers (the status line below is always on the page), so a row change is never silent.
  const [announcement, setAnnouncement] = useState("");

  /** Adds an empty row, puts the focus in its first field and announces it. */
  function addRow() {
    onChange([...rows, { year: "", amount: "", due_date: "" }]);
    focusLater(feeFieldId(idPrefix, rows.length, "year"));
    setAnnouncement(`Fee ${rows.length + 1} added.`);
  }

  /** Removes a row, puts the focus back on the Add fee button and announces it. */
  function removeRow(index: number) {
    onChange(rows.filter((_row, position) => position !== index));
    focusLater(`${idPrefix}-add-fee`);
    setAnnouncement(`Fee ${index + 1} removed. ${rows.length - 1} remaining.`);
  }

  /** Changes one field of one row. */
  function changeRow(index: number, field: keyof FeeRowValues, value: string) {
    onChange(rows.map((row, position) => (position === index ? { ...row, [field]: value } : row)));
  }

  return (
    <div className="grid gap-3 border-t pt-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="font-semibold">Annual fees</h3>
          <p className="text-sm text-muted-foreground">These fees are added to {appliesTo}. Staff can change them.</p>
        </div>
        <Button id={`${idPrefix}-add-fee`} variant="outline" onClick={addRow}>
          <PlusIcon /> Add fee
        </Button>
      </div>
      <p role="status" className="sr-only">
        {announcement}
      </p>
      {errors.fees && <p className="text-sm font-medium text-destructive">{errors.fees[0]}</p>}
      {loading && <LoadingNotice label="Loading the usual fees" compact />}
      {loadFailed && <p className="text-sm text-muted-foreground">The usual fees could not be loaded. Add the fee rows yourself.</p>}
      {!loading && rows.length === 0 && <p className="text-sm text-muted-foreground">No fees. The unit will be created without annual fees.</p>}

      {rows.length > 0 && (
        // Column titles for wider screens. On a phone each field shows its own title instead.
        <div aria-hidden="true" className="hidden items-center gap-2 text-xs font-medium text-muted-foreground sm:flex">
          <div className={cn("grid flex-1 gap-2", ROW_COLUMNS)}>
            <span>Year applicable</span>
            <span>Amount</span>
            <span>Due date</span>
          </div>
          <span className="size-11 shrink-0" />
        </div>
      )}

      <ul aria-label="Annual fees" className="grid gap-3">
        {rows.map((row, index) => {
          const pastDue = Boolean(asOf && row.due_date && row.due_date < asOf);
          return (
            <li key={index} className="grid gap-1">
              <div className="flex items-start gap-2">
                <div className={cn("grid flex-1 gap-2", ROW_COLUMNS)}>
                  <div className="grid gap-1">
                    <span aria-hidden="true" className="text-xs font-medium text-muted-foreground sm:hidden">Year applicable</span>
                    <Field id={feeFieldId(idPrefix, index, "year")} label={`Fee ${index + 1} year applicable`} error={errors[`fees[${index}].year`]?.[0]} hideLabel>
                    {(control) => (
                      <Input {...control} inputMode="numeric" placeholder="Year" value={row.year} onChange={(event) => changeRow(index, "year", event.target.value)} autoComplete="off" />
                    )}
                  </Field>
                  </div>
                  <div className="grid gap-1">
                    <span aria-hidden="true" className="text-xs font-medium text-muted-foreground sm:hidden">Amount</span>
                    <Field id={feeFieldId(idPrefix, index, "amount")} label={`Fee ${index + 1} amount`} error={errors[`fees[${index}].amount`]?.[0]} hideLabel>
                    {(control) => (
                      <Input {...control} inputMode="decimal" placeholder="Amount, for example 250.00" value={row.amount} onChange={(event) => changeRow(index, "amount", event.target.value)} autoComplete="off" />
                    )}
                  </Field>
                  </div>
                  <div className="grid gap-1">
                    <span aria-hidden="true" className="text-xs font-medium text-muted-foreground sm:hidden">Due date</span>
                    <Field id={feeFieldId(idPrefix, index, "due_date")} label={`Fee ${index + 1} due date`} error={errors[`fees[${index}].due_date`]?.[0]} hideLabel>
                    {(control) => <Input {...control} type="date" value={row.due_date} onChange={(event) => changeRow(index, "due_date", event.target.value)} />}
                  </Field>
                  </div>
                </div>
                <Button variant="ghost" aria-label={`Remove fee ${index + 1}`} onClick={() => removeRow(index)}>
                  <TrashIcon />
                </Button>
              </div>
              {/* A due date in the past is allowed (late registration), but staff should know what it does. */}
              {pastDue && <p className="text-xs font-medium text-warning">This due date has passed, so this fee will show as Overdue right away.</p>}
            </li>
          );
        })}
      </ul>
    </div>
  );
}
