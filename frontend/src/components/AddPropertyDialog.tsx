import { useEffect, useState, type FormEvent } from "react";

import { createProperty } from "../api/endpoints";
import { ApiError, type FieldErrors } from "../api/request";
import { useFeeRows } from "../hooks/useFeeRows";
import { useFocusTarget } from "../hooks/useFocusTarget";
import { propertySchema } from "../schemas/property";
import { parseForm } from "../schemas/parseForm";
import type { PropertySummary } from "../types/api";
import { FeeScheduleFields, feeFieldId } from "./FeeScheduleFields";
import { Alert } from "./ui/Alert";
import { WakingUpNotice } from "./LoadingNotice";
import { Button } from "./ui/Button";
import { Spinner } from "./ui/Spinner";
import { Dialog } from "./ui/Dialog";
import { Field } from "./ui/Field";
import { Input } from "./ui/Input";
import { PlusIcon, TrashIcon } from "./ui/icons";

interface AddPropertyDialogProps {
  open: boolean;
  onClose: () => void;
  /** Called with the new property after the server saved it. */
  onCreated: (property: PropertySummary) => void;
}

/** The "Add property" modal: an address, one or more units and the fee schedule every unit gets. */
export function AddPropertyDialog({ open, onClose, onCreated }: AddPropertyDialogProps) {
  return (
    <Dialog open={open} onClose={onClose} title="Add property">
      {open && <AddPropertyForm onCancel={onClose} onCreated={onCreated} />}
    </Dialog>
  );
}

interface AddPropertyFormProps {
  onCancel: () => void;
  onCreated: (property: PropertySummary) => void;
}

/** The form. It starts with one empty unit row and the default fee rows; staff add or remove rows as needed. */
function AddPropertyForm({ onCancel, onCreated }: AddPropertyFormProps) {
  const [address, setAddress] = useState("");
  const [unitLabels, setUnitLabels] = useState<string[]>([""]);
  const { rows: feeRows, setRows: setFeeRows, asOf, loading: feesLoading, loadFailed } = useFeeRows();
  const [errors, setErrors] = useState<FieldErrors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const focusLater = useFocusTarget();
  // Said out loud by screen readers (the status line in the form is always on the page).
  const [announcement, setAnnouncement] = useState("");

  // When errors appear, move the focus to the first field that has one.
  useEffect(() => {
    const firstInvalidId = findFirstInvalidFieldId(errors, unitLabels.length, feeRows.length);
    if (firstInvalidId) {
      document.getElementById(firstInvalidId)?.focus();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [errors]);

  /** Changes the text of one unit row. */
  function changeUnit(index: number, value: string) {
    setUnitLabels((previous) => previous.map((label, position) => (position === index ? value : label)));
  }

  /** Adds an empty unit row, puts the focus in it and announces it. */
  function addUnit() {
    setUnitLabels((previous) => [...previous, ""]);
    focusLater(`add-property-unit-${unitLabels.length}`);
    setAnnouncement(`Unit ${unitLabels.length + 1} added.`);
  }

  /** Removes one unit row (the last remaining row can't be removed), puts the focus on Add unit and announces it. */
  function removeUnit(index: number) {
    setUnitLabels((previous) => previous.filter((_label, position) => position !== index));
    focusLater("add-property-add-unit");
    setAnnouncement(`Unit ${index + 1} removed. ${unitLabels.length - 1} remaining.`);
  }

  /** Checks the form, then asks the server to create the property with its units and fees. */
  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);

    const parsed = parseForm(propertySchema, { address, units: unitLabels, fees: feeRows });
    if (!parsed.ok) {
      setErrors(parsed.errors);
      return;
    }

    setErrors({});
    setSubmitting(true);
    try {
      onCreated(await createProperty(parsed.data.address, parsed.data.units, parsed.data.fees));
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

      <Field id="add-property-address" label="Property address" error={errors.address?.[0]}>
        {(control) => (
          <Input {...control} data-autofocus value={address} onChange={(event) => setAddress(event.target.value)} placeholder="Enter property address" autoComplete="off" />
        )}
      </Field>

      <div className="grid gap-3 border-t pt-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="font-semibold">Units</h3>
            <p className="text-sm text-muted-foreground">Add one or more units</p>
          </div>
          <Button id="add-property-add-unit" variant="outline" onClick={addUnit}>
            <PlusIcon /> Add unit
          </Button>
        </div>
        <p role="status" className="sr-only">
          {announcement}
        </p>
        {errors.units && <p className="text-sm font-medium text-destructive">{errors.units[0]}</p>}

        <ul aria-label="Units" className="grid gap-3">
          {unitLabels.map((label, index) => (
            <li key={index} className="flex items-start gap-2">
              <div className="flex-1">
                <Field id={`add-property-unit-${index}`} label={`Unit ${index + 1} label`} error={errors[`units[${index}]`]?.[0]} hideLabel>
                  {(control) => (
                    <Input {...control} value={label} onChange={(event) => changeUnit(index, event.target.value)} placeholder="Unit label, for example 1A" autoComplete="off" />
                  )}
                </Field>
              </div>
              <Button
                variant="ghost"
                aria-label={`Remove unit ${index + 1}`}
                disabled={unitLabels.length === 1}
                onClick={() => removeUnit(index)}
              >
                <TrashIcon />
              </Button>
            </li>
          ))}
        </ul>
      </div>

      <FeeScheduleFields
        idPrefix="add-property"
        appliesTo="every unit of this property"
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
          {submitting ? "Creating..." : "Create property"}
        </Button>
      </div>
    </form>
  );
}

/** The id of the first field with an error: the address first, then the unit rows, then the fee rows from the top. */
function findFirstInvalidFieldId(errors: FieldErrors, unitCount: number, feeCount: number): string | null {
  if (errors.address) {
    return "add-property-address";
  }
  for (let index = 0; index < unitCount; index++) {
    if (errors[`units[${index}]`]) {
      return `add-property-unit-${index}`;
    }
  }
  for (let index = 0; index < feeCount; index++) {
    for (const field of ["year", "amount", "due_date"] as const) {
      if (errors[`fees[${index}].${field}`]) {
        return feeFieldId("add-property", index, field);
      }
    }
  }
  return null;
}

/** A readable name for an error key such as address or units[1]. */
function describeField(name: string): string {
  if (name === "address") {
    return "Property address";
  }
  const match = /^units\[(\d+)\]$/.exec(name);
  if (match) {
    return `Unit ${Number(match[1]) + 1}`;
  }
  const feeMatch = /^fees\[(\d+)\]\.(year|amount|due_date)$/.exec(name);
  if (feeMatch) {
    return `Fee ${Number(feeMatch[1]) + 1} ${feeMatch[2] === "due_date" ? "due date" : feeMatch[2]}`;
  }
  if (name === "fees") {
    return "Fees";
  }
  return name === "units" ? "Units" : "Form";
}
