import { z } from "zod";

import { PAYMENT_METHOD_VALUES } from "../lib/paymentMethods";

/** Same limit as the server (docs/BACKEND.md 4.3). The server stays the authority. */
export const MAX_REFERENCE_LENGTH = 50;

/**
 * Format checks for the record-payment form. The messages match the server's, so a user sees
 * the same wording either way. Rules that need data (overpayment, "not in the future" in the
 * office time zone) are server-only.
 */
export const paymentSchema = z.object({
  amount: z
    .string()
    .trim()
    .min(1, "Enter the amount.")
    .regex(/^\d+(\.\d+)?$/, "Enter a valid amount, for example 250.00.")
    .refine((value) => !/\.\d{3,}/.test(value), "Amount can have at most 2 decimal places.")
    .refine((value) => !/^0+(\.0+)?$/.test(value), "Amount must be greater than zero."),
  received_on: z
    .string()
    .trim()
    .min(1, "Enter the date the payment was received.")
    .regex(/^\d{4}-\d{2}-\d{2}$/, "Enter a valid date (YYYY-MM-DD).")
    .refine((value) => {
      const [year, month, day] = value.split("-").map(Number);
      const date = new Date(Date.UTC(year, month - 1, day));
      return date.getUTCFullYear() === year && date.getUTCMonth() === month - 1 && date.getUTCDate() === day;
    }, "Enter a valid date (YYYY-MM-DD)."),
  method: z
    .string()
    .min(1, "Select a payment method.")
    .refine((value) => PAYMENT_METHOD_VALUES.includes(value), "Choose check, cash or card."),
  reference: z.string().trim().max(MAX_REFERENCE_LENGTH, `Reference can be at most ${MAX_REFERENCE_LENGTH} characters.`),
});

export type PaymentFormValues = z.infer<typeof paymentSchema>;
