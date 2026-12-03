import { useEffect, useState, type FormEvent } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";

import { ApiError, type FieldErrors } from "../api/request";
import { useAuth } from "../auth/AuthContext";
import { FormErrorSummary } from "../components/FormErrorSummary";
import { WakingUpNotice } from "../components/LoadingNotice";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { Field } from "../components/ui/Field";
import { Input } from "../components/ui/Input";
import { Spinner } from "../components/ui/Spinner";
import { useDocumentTitle } from "../hooks/useDocumentTitle";
import { loginSchema } from "../schemas/login";
import { parseForm } from "../schemas/parseForm";

/** The sign-in page, the only public page. */
export function LoginPage() {
  useDocumentTitle("Sign in");
  const { username: signedInUser, signIn } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [values, setValues] = useState({ username: "", password: "" });
  const [errors, setErrors] = useState<FieldErrors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  // When a field has an error, move the focus to the first one, so a screen reader reads its message.
  useEffect(() => {
    const firstInvalidField = (["username", "password"] as const).find((name) => errors[name]);
    if (firstInvalidField) {
      document.getElementById(`login-${firstInvalidField}`)?.focus();
    }
  }, [errors]);

  // Someone who is already signed in has nothing to do here.
  if (signedInUser) {
    return <Navigate to="/" replace />;
  }

  /** Checks the form, then asks the server to sign the user in. */
  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);

    const parsed = parseForm(loginSchema, values);
    if (!parsed.ok) {
      setErrors(parsed.errors);
      return;
    }

    setErrors({});
    setSubmitting(true);
    try {
      await signIn(parsed.data.username, parsed.data.password);
      const returnTo = (location.state as { from?: string } | null)?.from ?? "/";
      navigate(returnTo, { replace: true });
    } catch (error) {
      if (error instanceof ApiError) {
        // Wrong credentials come back as a message for the whole form.
        setErrors(error.fields);
        setFormError(error.fields.non_field_errors?.[0] ?? (Object.keys(error.fields).length === 0 ? error.message : null));
      } else {
        setFormError("Something went wrong. Please try again.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="mx-auto grid min-h-screen max-w-md content-center gap-6 px-4 py-10">
      <h1 className="text-2xl font-semibold">Port Calder Rental Registry</h1>
      <Card className="p-5 sm:p-6">
        <h2 className="mb-4 text-lg font-semibold">Sign in</h2>
        <form onSubmit={handleSubmit} noValidate className="grid gap-4">
          <FormErrorSummary
            formError={formError}
            problems={[
              ...(errors.username ? [`Username: ${errors.username[0]}`] : []),
              ...(errors.password ? [`Password: ${errors.password[0]}`] : []),
            ]}
          />
          <Field id="login-username" label="Username" error={errors.username?.[0]}>
            {(control) => (
              <Input
                {...control}
                value={values.username}
                onChange={(event) => setValues({ ...values, username: event.target.value })}
                autoComplete="username"
                autoCapitalize="none"
              />
            )}
          </Field>
          <Field id="login-password" label="Password" error={errors.password?.[0]}>
            {(control) => (
              <Input
                {...control}
                type="password"
                value={values.password}
                onChange={(event) => setValues({ ...values, password: event.target.value })}
                autoComplete="current-password"
              />
            )}
          </Field>
          <Button type="submit" disabled={submitting}>
            {submitting && <Spinner />}
            {submitting ? "Signing in..." : "Sign in"}
          </Button>
          <WakingUpNotice active={submitting} />
        </form>
      </Card>
    </main>
  );
}
