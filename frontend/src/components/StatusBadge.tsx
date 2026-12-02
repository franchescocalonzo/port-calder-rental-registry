import { cn } from "../lib/cn";
import { STATUS_LABELS } from "../lib/status";
import type { FeeStatus } from "../types/api";

const STATUS_CLASSES: Record<FeeStatus, string> = {
  paid: "border-success/40 bg-success/10 text-success",
  partly_paid: "border-warning/40 bg-warning/10 text-warning",
  unpaid: "border-border bg-muted text-foreground",
  overdue: "border-destructive/40 bg-destructive/10 text-destructive",
};

/** The status as words. Color is extra emphasis only: the text always says the status. */
export function StatusBadge({ status }: { status: FeeStatus }) {
  return (
    <span className={cn("inline-block rounded-full border px-2.5 py-0.5 text-xs font-semibold", STATUS_CLASSES[status])}>
      {STATUS_LABELS[status]}
    </span>
  );
}
