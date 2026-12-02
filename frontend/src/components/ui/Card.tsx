import type { HTMLAttributes } from "react";

import { cn } from "../../lib/cn";

/** A bordered panel in the shadcn style. */
export function Card({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("rounded-xl border bg-card text-card-foreground shadow-xs", className)} {...props} />;
}
