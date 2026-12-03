import { z } from "zod";

import type { FeeInput } from "../types/api";

/** One fee row as typed in a form: everything is text until it is checked. */
export interface FeeRowValues {
  year: string;
  amount: string;
  due_date: string;
}

/** Format checks for one fee row. Same limits as the server (docs/BACKEND.md); the server stays the authority. */
const feeRowSchema = z
  .object({
    year: z
      .string()
      .trim()
      .regex(/^\d{4}$/, "Enter a 4-digit year, for example 2027."),
    amount: z
      .string()
      .trim()
      .regex(/^\d+(\.\d{1,2})?$/, "Enter an amount such as 250.00.")
      // Text check only (no arithmetic on money): at least one non-zero digit.
      .refine((value) => /[1-9]/.test(value), "Amount must be greater than zero."),
    due_date: z.string().trim().regex(/^\d{4}-\d{2}-\d{2}$/, "Enter the due date."),
  })
  .transform((row): FeeInput => ({ year: Number(row.year), amount: row.amount, due_date: row.due_date }));

/** The fee rows of a form. The same year twice is a mistake: the error sits on the second row, like the server does. */
export const feeRowsSchema = z.array(feeRowSchema).superRefine((rows, context) => {
  const seenYears = new Set<number>();
  rows.forEach((row, index) => {
    if (seenYears.has(row.year)) {
      context.addIssue({ code: "custom", message: "This year is used more than once.", path: [index, "year"] });
    }
    seenYears.add(row.year);
  });
});

/** Turns the fees sent by the server into form rows. */
export function toFeeRowValues(fees: FeeInput[]): FeeRowValues[] {
  return fees.map((fee) => ({ year: String(fee.year), amount: fee.amount, due_date: fee.due_date }));
}
