/**
 * The payment methods the API accepts, with the label staff see.
 * The same list feeds the dropdown and the validation schema, so they cannot drift apart.
 */
export const PAYMENT_METHODS = [
  { value: "check", label: "Check" },
  { value: "cash", label: "Cash" },
  { value: "card", label: "Card" },
] as const;

export const PAYMENT_METHOD_VALUES: string[] = PAYMENT_METHODS.map((method) => method.value);

/** The label for a method value from the API, or the value itself if it is unknown. */
export function paymentMethodLabel(value: string): string {
  return PAYMENT_METHODS.find((method) => method.value === value)?.label ?? value;
}
