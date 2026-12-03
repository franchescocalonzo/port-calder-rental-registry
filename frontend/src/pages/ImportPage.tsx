import { useEffect, useState, type FormEvent } from "react";

import { importRegistry } from "../api/endpoints";
import { ApiError, type FieldErrors } from "../api/request";
import { ImportGuide } from "../components/ImportGuide";
import { FormErrorSummary } from "../components/FormErrorSummary";
import { WakingUpNotice } from "../components/LoadingNotice";
import { Alert } from "../components/ui/Alert";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { Field } from "../components/ui/Field";
import { Input } from "../components/ui/Input";
import { Spinner } from "../components/ui/Spinner";
import { useDocumentTitle } from "../hooks/useDocumentTitle";
import type { ImportSummary } from "../types/api";

const MAX_FILE_BYTES = 1024 * 1024;

/** A one-line description of what an import did. */
function describeSummary(summary: ImportSummary): string {
  return (
    `Import finished: ${summary.properties_created} properties, ${summary.units_created} units, ` +
    `${summary.fees_created} fees and ${summary.payments_created} payments added; ` +
    `${summary.payments_skipped} payments skipped because they were already recorded.`
  );
}

/** Staff upload a registry file in the same format as the seed file. The server checks everything. */
export function ImportPage() {
  useDocumentTitle("Import");
  const [file, setFile] = useState<File | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const [problems, setProblems] = useState<FieldErrors>({});
  const [failureMessage, setFailureMessage] = useState<string | null>(null);
  const [summary, setSummary] = useState<ImportSummary | null>(null);
  const [uploading, setUploading] = useState(false);
  // Counts the attempts, so the same file error is announced again if it happens twice in a row.
  const [attempt, setAttempt] = useState(0);

  // A file problem puts the focus back on the file field, where its message is.
  useEffect(() => {
    if (fileError) {
      document.getElementById("import-file")?.focus();
    }
  }, [fileError, attempt]);

  /** Quick checks in the browser: a file was chosen, it is a .json file and it is not too big. */
  function checkFile(chosenFile: File | null): string | null {
    if (!chosenFile) {
      return "Choose a file to upload.";
    }
    if (!chosenFile.name.toLowerCase().endsWith(".json")) {
      return "The file must be a .json file.";
    }
    if (chosenFile.size > MAX_FILE_BYTES) {
      return "The file is larger than 1 MB.";
    }
    return null;
  }

  /** Uploads the file and shows either the counts or every problem with its location. */
  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSummary(null);
    setProblems({});
    setFailureMessage(null);

    const problem = checkFile(file);
    setAttempt((count) => count + 1);
    setFileError(problem);
    if (problem || !file) {
      return;
    }

    setUploading(true);
    try {
      setSummary(await importRegistry(file));
    } catch (error) {
      if (error instanceof ApiError) {
        setFailureMessage(error.message);
        setProblems(error.fields);
      } else {
        setFailureMessage("Something went wrong. Please try again.");
      }
    } finally {
      setUploading(false);
    }
  }

  return (
    <div className="grid max-w-2xl gap-5">
      <h1 className="text-2xl font-semibold">Import registry file</h1>
      <p className="text-muted-foreground">Upload a JSON file in the same format as the seed file. Either everything is imported or nothing is.</p>

      <Card className="p-5">
        <form onSubmit={handleSubmit} noValidate className="grid gap-4">
          {fileError && <FormErrorSummary key={attempt} problems={[`Registry file: ${fileError}`]} />}
          <Field id="import-file" label="Registry file" error={fileError ?? undefined} hint="A .json file, up to 1 MB.">
            {(control) => (
              <Input
                {...control}
                type="file"
                accept=".json,application/json"
                onChange={(event) => {
                  setFile(event.target.files?.[0] ?? null);
                  setFileError(null);
                }}
                className="py-2"
              />
            )}
          </Field>
          <Button type="submit" disabled={uploading} className="w-full sm:w-fit">
            {uploading && <Spinner />}
            {uploading ? "Uploading..." : "Upload"}
          </Button>
          <WakingUpNotice active={uploading} />
        </form>
      </Card>

      {summary && <Alert tone="success">{describeSummary(summary)}</Alert>}

      {failureMessage && (
        <Alert tone="error">
          <p className="font-medium">{failureMessage}</p>
          {Object.keys(problems).length > 0 && (
            <ul className="mt-2 list-disc pl-5">
              {Object.entries(problems).flatMap(([location, messages]) =>
                messages.map((message) => (
                  <li key={`${location}-${message}`}>
                    <code className="text-xs">{location}</code>: {message}
                  </li>
                )),
              )}
            </ul>
          )}
          <p className="mt-2">Nothing was saved.</p>
        </Alert>
      )}

      <ImportGuide />
    </div>
  );
}
