import { Alert } from "./ui/Alert";

interface FormErrorSummaryProps {
  /** A message about the whole form, such as "Wrong username or password.". */
  formError?: string | null;
  /** One line per field with a problem, such as "Username: Enter your username.". */
  problems: string[];
}

/**
 * The error box at the top of a form. It uses role="alert", so a screen reader announces it as soon as it
 * appears. Each field also shows its own message beside it. Renders nothing when there is nothing to say.
 */
export function FormErrorSummary({ formError, problems }: FormErrorSummaryProps) {
  if (!formError && problems.length === 0) {
    return null;
  }
  return (
    <Alert tone="error">
      {problems.length > 0 && <p className="font-medium">Please fix the following:</p>}
      <ul className={problems.length > 0 ? "mt-1 list-disc pl-5" : undefined}>
        {formError && <li className={problems.length > 0 ? undefined : "list-none"}>{formError}</li>}
        {problems.map((problem) => (
          <li key={problem}>{problem}</li>
        ))}
      </ul>
    </Alert>
  );
}
