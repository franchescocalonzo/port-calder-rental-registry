/**
 * Shows an API money string such as "1036.00" as "$1,036.00".
 * Money stays a string end to end: the UI formats it and never does arithmetic on it.
 */
export function formatMoney(value: string): string {
  const [whole = "0", cents = "00"] = value.split(".");
  const groupedWhole = whole.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return `$${groupedWhole}.${cents}`;
}

/** True for "0", "0.00" and similar, without converting to a number. */
export function isZeroMoney(value: string): boolean {
  return /^0+(\.0+)?$/.test(value);
}
