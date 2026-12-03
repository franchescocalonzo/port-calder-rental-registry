import type { FieldErrors } from "../api/request";
import type { FeeRowValues } from "../schemas/fees";
import { Button } from "./ui/Button";
import { Field } from "./ui/Field";
import { Input } from "./ui/Input";
import { PlusIcon, TrashIcon } from "./ui/icons";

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

/** The "Fee schedule" section: one row per fee year (year, amount, due date) that is added to the new unit(s). */
export function FeeScheduleFields({ idPrefix, appliesTo, rows, onChange, errors, asOf, loading, loadFailed }: FeeScheduleFieldsProps) {
  /** Changes one field of one row. */
  function changeRow(index: number, field: keyof FeeRowValues, value: string) {
    onChange(rows.map((row, position) => (position === index ? { ...row, [field]: value } : row)));
  }

  return (
    <div className="grid gap-3 border-t pt-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="font-semibold">Fee schedule</h3>
          <p className="text-sm text-muted-foreground">These fees are added to {appliesTo}. Staff can change them.</p>
        </div>
        <Button variant="outline" onClick={() => onChange([...rows, { year: "", amount: "", due_date: "" }])}>
          <PlusIcon /> Add fee
        </Button>
      </div>
      {errors.fees && <p className="text-sm font-medium text-destructive">{errors.fees[0]}</p>}
      {loading && <p role="status" className="text-sm text-muted-foreground">Loading the usual fees...</p>}
      {loadFailed && <p className="text-sm text-muted-foreground">The usual fees could not be loaded. Add the fee rows yourself.</p>}
      {!loading && rows.length === 0 && <p className="text-sm text-muted-foreground">No fees. The unit will be created without annual fees.</p>}

      <ul aria-label="Fees" className="grid gap-3">
        {rows.map((row, index) => {
          const pastDue = Boolean(asOf && row.due_date && row.due_date < asOf);
          return (
            <li key={index} className="grid gap-1">
              <div className="flex items-start gap-2">
                <div className="grid flex-1 gap-2 sm:grid-cols-[6rem_1fr_1fr]">
                  <Field id={feeFieldId(idPrefix, index, "year")} label={`Fee ${index + 1} year`} error={errors[`fees[${index}].year`]?.[0]} hideLabel>
                    {(control) => (
                      <Input {...control} inputMode="numeric" placeholder="Year" value={row.year} onChange={(event) => changeRow(index, "year", event.target.value)} autoComplete="off" />
                    )}
                  </Field>
                  <Field id={feeFieldId(idPrefix, index, "amount")} label={`Fee ${index + 1} amount`} error={errors[`fees[${index}].amount`]?.[0]} hideLabel>
                    {(control) => (
                      <Input {...control} inputMode="decimal" placeholder="Amount, for example 250.00" value={row.amount} onChange={(event) => changeRow(index, "amount", event.target.value)} autoComplete="off" />
                    )}
                  </Field>
                  <Field id={feeFieldId(idPrefix, index, "due_date")} label={`Fee ${index + 1} due date`} error={errors[`fees[${index}].due_date`]?.[0]} hideLabel>
                    {(control) => <Input {...control} type="date" value={row.due_date} onChange={(event) => changeRow(index, "due_date", event.target.value)} />}
                  </Field>
                </div>
                <Button variant="ghost" aria-label={`Remove fee ${index + 1}`} onClick={() => onChange(rows.filter((_row, position) => position !== index))}>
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
