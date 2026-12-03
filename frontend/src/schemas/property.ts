import { z } from "zod";

import { feeRowsSchema } from "./fees";

/** Same limits as the server (docs/BACKEND.md 4.8). The server stays the authority. */
export const MAX_ADDRESS_LENGTH = 200;
export const MAX_UNIT_LABEL_LENGTH = 20;

const unitLabel = z
  .string()
  .trim()
  .min(1, "Enter the unit label.")
  .max(MAX_UNIT_LABEL_LENGTH, `The unit label can be at most ${MAX_UNIT_LABEL_LENGTH} characters.`);

/** Format checks for the add-property form. Whether the address is already used is checked by the server. */
export const propertySchema = z
  .object({
    address: z.string().trim().min(1, "Enter the address.").max(MAX_ADDRESS_LENGTH, `The address can be at most ${MAX_ADDRESS_LENGTH} characters.`),
    units: z.array(unitLabel).min(1, "Add at least one unit."),
    fees: feeRowsSchema,
  })
  .superRefine((value, context) => {
    // The same label twice in the list is a mistake. The error sits on the second one, like the server does.
    const seen = new Set<string>();
    value.units.forEach((label, index) => {
      const key = label.trim().toLowerCase();
      if (key && seen.has(key)) {
        context.addIssue({ code: "custom", message: "This unit label is used more than once.", path: ["units", index] });
      }
      seen.add(key);
    });
  });

/** Format checks for the add-unit form. */
export const unitSchema = z.object({ label: unitLabel, fees: feeRowsSchema });
