import type { FeeStatus } from "../types/api";

/** The text shown for each status. Status is always shown as text, never by color alone. */
export const STATUS_LABELS: Record<FeeStatus, string> = {
  paid: "Paid",
  partly_paid: "Partly paid",
  unpaid: "Unpaid",
  overdue: "Overdue",
};

/** The statuses in the order the filter lists them. Units and properties use the same four words as fees. */
export const STATUS_VALUES: FeeStatus[] = ["paid", "partly_paid", "unpaid", "overdue"];
