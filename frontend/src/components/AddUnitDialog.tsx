import { useEffect, useState, type FormEvent } from "react";

import { addUnit } from "../api/endpoints";
import { ApiError, type FieldErrors } from "../api/request";
import { useFeeRows } from "../hooks/useFeeRows";
import { parseForm } from "../schemas/parseForm";
import { unitSchema } from "../schemas/property";
import type { AddedUnit } from "../types/api";
import { FeeScheduleFields, feeFieldId } from "./FeeScheduleFields";
import { Alert } from "./ui/Alert";
import { WakingUpNotice } from "./LoadingNotice";
import { Button } from "./ui/Button";
import { Spinner } from "./ui/Spinner";
import { Dialog } from "./ui/Dialog";
import { Field } from "./ui/Field";
import { Input } from "./ui/Input";

interface AddUnitDialogProps {
  /** The property to add the unit to, or null when the dialog is closed. */
  propertyId: number | null;
  onClose: () => void;
  /** Called with the new unit after the server saved it. */
  onAdded: (unit: AddedUnit) => void;
}

/** The "Add unit" modal: one label and the fee schedule of the unit (pre-filled with the usual fees still ahead). */
export function AddUnitDialog({ propertyId, onClose, onAdded }: AddUnitDialogProps) {
  return (
    <Dialog open={propertyId !== null} onClose={onClose} title="Add unit">
      {propertyId !== null && <AddUnitForm propertyId={propertyId} onCancel={onClose} onAdded={onAdded} />}
    </Dialog>
  );
}

interface AddUnitFormProps {
  propertyId: number;
  onCancel: () => void;
  onAdded: (unit: AddedUnit) => void;
}

/** The form: the unit label and the fee rows. */
function AddUnitForm({ propertyId, onCancel, onAdded }: AddUnitFormProps) {
  const [label, setLabel] = useState("");
  const { rows: feeRows, setRows: setFeeRows, asOf, loading: feesLoading, loadFailed } = useFeeRows();
  const [errors, setErrors] = useState<FieldErrors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  // When a field has an error, move the focus to the first one: the label, then the fee rows.
  useEffect(() => {
    document.getElementById(findFirstInvalidFieldId(errors, feeRows.length) ?? "")?.focus();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [errors]);

  /** Checks the label, then asks the server to add the unit. */
  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);

    const parsed = parseForm(unitSchema, { label, fees: feeRows });
    if (!parsed.ok) {
      setErrors(parsed.errors);
      return;
    }

    setErrors({});
    setSubmitting(true);
    try {
      onAdded(await addUnit(propertyId, parsed.data.label, parsed.data.fees));
    } catch (error) {
      if (error instanceof ApiError) {
        setErrors(error.fields);
        setFormError(Object.keys(error.fields).length === 0 ? error.message : null);
      } else {
        setFormError("Something went wrong. Please try again.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  const problems = Object.entries(errors).map(([name, messages]) => `${describeField(name)}: ${messages[0]}`);

  return (
    <form onSubmit={handleSubmit} noValidate className="grid gap-4">
      {(problems.length > 0 || formError) && (
        <Alert tone="error">
          <p className="font-medium">Please fix the following:</p>
          <ul className="mt-1 list-disc pl-5">
            {formError && <li>{formError}</li>}
            {problems.map((problem) => (
              <li key={problem}>{problem}</li>
            ))}
          </ul>
        </Alert>
      )}
      <Field id="add-unit-label" label="Unit label" hint="For example 1A or 101." error={errors.label?.[0]}>
        {(control) => <Input {...control} data-autofocus value={label} onChange={(event) => setLabel(event.target.value)} autoComplete="off" />}
      </Field>
      <FeeScheduleFields
        idPrefix="add-unit"
        appliesTo="this unit"
        rows={feeRows}
        onChange={setFeeRows}
        errors={errors}
        asOf={asOf}
        loading={feesLoading}
        loadFailed={loadFailed}
      />
      <WakingUpNotice active={submitting} />

      <div className="flex flex-col-reverse gap-2 border-t pt-4 sm:flex-row sm:justify-end">
        <Button variant="outline" onClick={onCancel}>
          Cancel
        </Button>
        <Button type="submit" disabled={submitting || feesLoading}>
          {submitting && <Spinner />}
          {submitting ? "Adding..." : "Add unit"}
        </Button>
      </div>
    </form>
  );
}

/** The id of the first field with an error: the label, then the fee rows from the top. */
function findFirstInvalidFieldId(errors: FieldErrors, feeCount: number): string | null {
  if (errors.label) {
    return "add-unit-label";
  }
  for (let index = 0; index < feeCount; index++) {
    for (const field of ["year", "amount", "due_date"] as const) {
      if (errors[`fees[${index}].${field}`]) {
        return feeFieldId("add-unit", index, field);
      }
    }
  }
  return null;
}

/** A readable name for an error key such as label or fees[0].amount. */
function describeField(name: string): string {
  if (name === "label") {
    return "Unit label";
  }
  const feeMatch = /^fees\[(\d+)\]\.(year|amount|due_date)$/.exec(name);
  if (feeMatch) {
    return `Fee ${Number(feeMatch[1]) + 1} ${feeMatch[2] === "due_date" ? "due date" : feeMatch[2]}`;
  }
  return name === "fees" ? "Fees" : "Form";
}
