import { cn } from "../lib/cn";
import { STATUS_LABELS } from "../lib/status";
import type { FeeStatus } from "../types/api";

const PILL_CLASSES = "inline-block shrink-0 rounded-full border px-2.5 py-0.5 text-xs font-semibold";

const FEE_STATUS_CLASSES: Record<FeeStatus, string> = {
  paid: "border-success/40 bg-success/10 text-success",
  partly_paid: "border-warning/40 bg-warning/10 text-warning",
  unpaid: "border-warning/40 bg-warning/10 text-warning",
  overdue: "border-destructive/40 bg-destructive/10 text-destructive",
};

/** The status of a fee as words. Color is extra emphasis only: the text always says the status. */
export function StatusBadge({ status }: { status: FeeStatus }) {
  return <span className={cn(PILL_CLASSES, FEE_STATUS_CLASSES[status])}>{STATUS_LABELS[status]}</span>;
}

/** The state of a whole property with what it owes, such as "Overdue $686.00". Hidden when the property has no fees. */
export function PropertyStatusPill({ status, amount }: { status: FeeStatus | null; amount: string }) {
  if (status === null) {
    return null;
  }
  return (
    <span className={cn("rounded-full border px-3 py-1 text-sm font-semibold", FEE_STATUS_CLASSES[status])}>
      {STATUS_LABELS[status]} {amount}
    </span>
  );
}
