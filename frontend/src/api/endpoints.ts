import type { ImportSummary, LoginResult, PaymentInput, PropertyDetail, PropertyList } from "../types/api";
import { request } from "./request";

/** Exchanges a username and password for a token. */
export function login(username: string, password: string): Promise<LoginResult> {
  return request<LoginResult>("/api/auth/login/", { method: "POST", json: { username, password } });
}

/** Ends the session on the server. */
export function logout(): Promise<void> {
  return request<void>("/api/auth/logout/", { method: "POST" });
}

/** The properties list, optionally filtered by address. */
export function listProperties(search: string, signal?: AbortSignal): Promise<PropertyList> {
  const query = search ? `?search=${encodeURIComponent(search)}` : "";
  return request<PropertyList>(`/api/properties/${query}`, { signal });
}

/** One property with its units, fees and payment history. */
export function getProperty(id: string, signal?: AbortSignal): Promise<PropertyDetail> {
  return request<PropertyDetail>(`/api/properties/${encodeURIComponent(id)}/`, { signal });
}

/** Records a payment against a fee. */
export function recordPayment(feeId: number, payment: PaymentInput): Promise<unknown> {
  return request<unknown>(`/api/fees/${feeId}/payments/`, { method: "POST", json: payment });
}

/** Uploads a registry file in the same format as the seed file. */
export function importRegistry(file: File): Promise<ImportSummary> {
  const formData = new FormData();
  formData.append("file", file);
  return request<ImportSummary>("/api/import/", { method: "POST", formData });
}
