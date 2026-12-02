import { useEffect, useState, type FormEvent } from "react";

import { addUnit } from "../api/endpoints";
import { ApiError, type FieldErrors } from "../api/request";
import { parseForm } from "../schemas/parseForm";
import { unitSchema } from "../schemas/property";
import type { AddedUnit } from "../types/api";
import { Alert } from "./ui/Alert";
import { Button } from "./ui/Button";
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

/** The "Add unit" modal: one label. The server gives the unit the registry's usual annual fees. */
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

/** The form with its single field. */
function AddUnitForm({ propertyId, onCancel, onAdded }: AddUnitFormProps) {
  const [label, setLabel] = useState("");
  const [errors, setErrors] = useState<FieldErrors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  // When the label has an error, move the focus back to it.
  useEffect(() => {
    if (errors.label) {
      document.getElementById("add-unit-label")?.focus();
    }
  }, [errors]);

  /** Checks the label, then asks the server to add the unit. */
  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);

    const parsed = parseForm(unitSchema, { label });
    if (!parsed.ok) {
      setErrors(parsed.errors);
      return;
    }

    setErrors({});
    setSubmitting(true);
    try {
      onAdded(await addUnit(propertyId, parsed.data.label));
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

  return (
    <form onSubmit={handleSubmit} noValidate className="grid gap-4">
      {(errors.label || formError) && (
        <Alert tone="error">
          <p className="font-medium">Please fix the following:</p>
          <ul className="mt-1 list-disc pl-5">
            <li>{formError ?? `Unit label: ${errors.label?.[0]}`}</li>
          </ul>
        </Alert>
      )}
      <Field id="add-unit-label" label="Unit label" hint="For example 1A or 101." error={errors.label?.[0]}>
        {(control) => <Input {...control} data-autofocus value={label} onChange={(event) => setLabel(event.target.value)} autoComplete="off" />}
      </Field>
      <div className="flex flex-col-reverse gap-2 border-t pt-4 sm:flex-row sm:justify-end">
        <Button variant="outline" onClick={onCancel}>
          Cancel
        </Button>
        <Button type="submit" disabled={submitting}>
          {submitting ? "Adding..." : "Add unit"}
        </Button>
      </div>
    </form>
  );
}
