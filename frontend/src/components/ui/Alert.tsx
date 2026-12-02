import type { HTMLAttributes } from "react";

import { cn } from "../../lib/cn";

type AlertTone = "error" | "success" | "info";

const TONE_CLASSES: Record<AlertTone, string> = {
  error: "border-destructive/40 bg-destructive/5 text-destructive",
  success: "border-success/40 bg-success/5 text-success",
  info: "border-border bg-muted text-foreground",
};

interface AlertProps extends HTMLAttributes<HTMLDivElement> {
  tone?: AlertTone;
}

/**
 * A message box. Errors use role="alert" and the rest role="status", so screen readers announce them
 * as soon as they appear. The words carry the meaning, not the color.
 */
export function Alert({ tone = "info", className, ...props }: AlertProps) {
  return (
    <div
      role={tone === "error" ? "alert" : "status"}
      className={cn("rounded-lg border px-4 py-3 text-sm", TONE_CLASSES[tone], className)}
      {...props}
    />
  );
}
