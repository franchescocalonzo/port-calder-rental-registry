import type { InputHTMLAttributes, SelectHTMLAttributes } from "react";

import { cn } from "../../lib/cn";

const CONTROL_CLASSES =
  "block min-h-11 w-full rounded-md border border-input bg-background px-3 text-sm shadow-xs " +
  "placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring " +
  "disabled:cursor-not-allowed disabled:opacity-50 aria-invalid:border-destructive md:min-h-10";

/** A text-like input in the shadcn style. */
export function Input({ className, ...props }: InputHTMLAttributes<HTMLInputElement>) {
  return <input className={cn(CONTROL_CLASSES, className)} {...props} />;
}

/** A native dropdown in the shadcn style. Native, so keyboard and phone pickers work out of the box. */
export function Select({ className, ...props }: SelectHTMLAttributes<HTMLSelectElement>) {
  return <select className={cn(CONTROL_CLASSES, className)} {...props} />;
}
