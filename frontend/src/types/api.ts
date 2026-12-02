/** Types that match the API responses (docs/BACKEND.md section 5). Money is a string such as "250.00". */

export type FeeStatus = "paid" | "partly_paid" | "unpaid" | "overdue";

export interface PropertySummary {
  id: number;
  code: string;
  address: string;
  unit_count: number;
  outstanding_balance: string;
  overdue_balance: string;
}

export interface PropertyList {
  count: number;
  results: PropertySummary[];
}

export interface Payment {
  id: number;
  amount: string;
  received_on: string;
  method: string;
  reference: string;
  created_at: string;
  /** Username of whoever entered it, or null for payments loaded by the startup seed. */
  created_by: string | null;
}

export interface Fee {
  id: number;
  year: number;
  amount: string;
  due_date: string;
  amount_paid: string;
  balance: string;
  status: FeeStatus;
  payments: Payment[];
}

export interface Unit {
  id: number;
  label: string;
  fees: Fee[];
}

export interface PropertyDetail {
  id: number;
  code: string;
  address: string;
  outstanding_balance: string;
  units: Unit[];
}

export interface PaymentInput {
  amount: string;
  received_on: string;
  method: string;
  reference: string;
}

export interface LoginResult {
  token: string;
  username: string;
}

export interface ImportSummary {
  properties_created: number;
  units_created: number;
  fees_created: number;
  payments_created: number;
  payments_skipped: number;
}
