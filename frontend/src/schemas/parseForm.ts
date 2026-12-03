import type { ZodType } from "zod";

import type { FieldErrors } from "../api/request";

export type ParseResult<T> = { ok: true; data: T } | { ok: false; errors: FieldErrors };

/**
 * Checks form values against a schema. On failure returns the messages per field
 * (the first problem of each field), in the same shape the API uses for its field errors.
 */
export function parseForm<T>(schema: ZodType<T>, values: unknown): ParseResult<T> {
  const result = schema.safeParse(values);
  if (result.success) {
    return { ok: true, data: result.data };
  }
  const errors: FieldErrors = {};
  for (const issue of result.error.issues) {
    // A problem inside a list keeps its position, like the API does: units[1], or fees[0].year for a field of a row.
    const [first, second, third] = issue.path;
    let field = "non_field_errors";
    if (first !== undefined) {
      field = typeof second === "number" ? `${String(first)}[${second}]` : String(first);
      if (typeof second === "number" && third !== undefined) {
        field += `.${String(third)}`;
      }
    }
    if (!errors[field]) {
      errors[field] = [issue.message];
    }
  }
  return { ok: false, errors };
}
