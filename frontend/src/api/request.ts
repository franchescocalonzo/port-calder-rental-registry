import { getStoredToken } from "../auth/tokenStorage";

const API_URL: string = (import.meta.env.VITE_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

/** Messages per field, as the API sends them: { amount: ["..."] }. */
export type FieldErrors = Record<string, string[]>;

/** An error answered by the API (or a network failure), in one shape. */
export class ApiError extends Error {
  status: number;
  code: string;
  requestId: string | undefined;
  fields: FieldErrors;

  constructor(status: number, code: string, message: string, requestId?: string, fields: FieldErrors = {}) {
    super(message);
    this.status = status;
    this.code = code;
    this.requestId = requestId;
    this.fields = fields;
  }
}

let unauthorizedHandler: (() => void) | null = null;

/** Registers what to do when the API says the token is no longer valid (sign the user out). */
export function setUnauthorizedHandler(handler: (() => void) | null): void {
  unauthorizedHandler = handler;
}

interface RequestOptions {
  method?: string;
  json?: unknown;
  formData?: FormData;
  signal?: AbortSignal;
}

/** True when a request was cancelled on purpose (for example a newer search replaced it). */
export function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === "AbortError";
}

/** Reads the response body as JSON, or null when there is none or it is not JSON. */
async function readJsonBody(response: Response): Promise<unknown> {
  try {
    return await response.json();
  } catch {
    return null;
  }
}

/** Turns the standard error body ({ error: { code, message, request_id, fields } }) into an ApiError. */
function buildApiError(status: number, body: unknown): ApiError {
  const error = (body as { error?: Record<string, unknown> } | null)?.error;
  if (error && typeof error === "object") {
    return new ApiError(
      status,
      String(error.code ?? "error"),
      String(error.message ?? "Something went wrong."),
      typeof error.request_id === "string" ? error.request_id : undefined,
      (error.fields as FieldErrors | undefined) ?? {},
    );
  }
  return new ApiError(status, "error", "Something went wrong. Please try again.");
}

/**
 * Calls the API. Adds the token, sends JSON or a file, and turns every failure into an ApiError.
 * A 204 answer (no body) returns undefined.
 */
export async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" };
  const token = getStoredToken();
  if (token) {
    headers.Authorization = `Token ${token}`;
  }

  let body: BodyInit | undefined;
  if (options.formData) {
    // No Content-Type here: the browser adds it, with the multipart boundary.
    body = options.formData;
  } else if (options.json !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(options.json);
  }

  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, { method: options.method ?? "GET", headers, body, signal: options.signal });
  } catch (error) {
    if (isAbortError(error)) {
      throw error;
    }
    throw new ApiError(0, "network_error", "Could not reach the server. Check your connection and try again.");
  }

  if (response.status === 204) {
    return undefined as T;
  }
  const data = await readJsonBody(response);
  if (response.ok) {
    return data as T;
  }
  if (response.status === 401 && token) {
    unauthorizedHandler?.();
  }
  throw buildApiError(response.status, data);
}
