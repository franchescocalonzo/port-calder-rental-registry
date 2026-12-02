import { ApiError } from "../api/request";
import { Alert } from "./ui/Alert";

/**
 * Shows a failed request in words. For unexpected failures it also shows the request id,
 * so a staff member can quote it to support and the logs can be searched for it.
 */
export function ErrorNotice({ error }: { error: ApiError }) {
  const isUnexpected = error.status === 0 || error.status >= 500;
  return (
    <Alert tone="error">
      <p>{error.message}</p>
      {isUnexpected && error.requestId && <p className="mt-1 text-xs">Reference: {error.requestId}</p>}
    </Alert>
  );
}
