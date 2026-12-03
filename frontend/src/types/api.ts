/** Types that match the API responses (docs/BACKEND.md section 5). Money is a string such as "250.00". */

export type FeeStatus = "paid" | "partly_paid" | "unpaid" | "overdue";

export interface PropertySummary {
  id: number;
  code: string;
  address: string;
  unit_count: number;
  outstanding_balance: string;
  overdue_balance: string;
  /** One of the four statuses for the whole property, worked out by the server. Null when it has no fees. */
  status: FeeStatus | null;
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
  /** What is still owed on all the unit's fees. */
  outstanding_balance: string;
  /** One of the four statuses for the whole unit, worked out by the server. Null when the unit has no fees. */
  status: FeeStatus | null;
  fees: Fee[];
}

export interface PropertyDetail {
  id: number;
  code: string;
  address: string;
  outstanding_balance: string;
  /** One of the four statuses for the whole property, worked out by the server. Null when it has no fees. */
  status: FeeStatus | null;
  /** Today's date in the office time zone (YYYY-MM-DD). Used to prefill the payment date. */
  as_of: string;
  units: Unit[];
}

/** One fee row of the add-property and add-unit forms, and of the default schedule. */
export interface FeeInput {
  year: number;
  amount: string;
  due_date: string;
}

/** The fees a new unit gets by default, and today's date in the office time zone. */
export interface FeeSchedule {
  count: number;
  as_of: string;
  results: FeeInput[];
}

export interface AddedUnit {
  id: number;
  label: string;
  fees_created: number;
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
