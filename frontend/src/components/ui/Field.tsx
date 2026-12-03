import type { ReactNode } from "react";

/** The accessibility attributes a control needs to be tied to its label, hint and error. */
export interface FieldControlProps {
  id: string;
  "aria-invalid": true | undefined;
  "aria-required": true | undefined;
  "aria-describedby": string | undefined;
}

interface FieldProps {
  id: string;
  label: string;
  error?: string;
  hint?: string;
  optional?: boolean;
  /** Hides the label visually but keeps it for screen readers, for a field whose purpose is clear from its place. */
  hideLabel?: boolean;
  /** Renders the control, given the attributes that connect it to the label and the messages. */
  children: (controlProps: FieldControlProps) => ReactNode;
}

/** A labelled form field with an optional hint and an error shown right under the control. */
export function Field({ id, label, error, hint, optional, hideLabel, children }: FieldProps) {
  const hintId = hint ? `${id}-hint` : undefined;
  const errorId = error ? `${id}-error` : undefined;
  const describedBy = [hintId, errorId].filter(Boolean).join(" ") || undefined;
  return (
    <div className="grid gap-1.5">
      <label htmlFor={id} className={hideLabel ? "sr-only" : "text-sm font-medium"}>
        {label}
        {optional && <span className="font-normal text-muted-foreground"> (optional)</span>}
      </label>
      {children({ id, "aria-invalid": error ? true : undefined, "aria-required": optional ? undefined : true, "aria-describedby": describedBy })}
      {hint && (
        <p id={hintId} className="text-sm text-muted-foreground">
          {hint}
        </p>
      )}
      {error && (
        <p id={errorId} className="text-sm font-medium text-destructive">
          {error}
        </p>
      )}
    </div>
  );
}
