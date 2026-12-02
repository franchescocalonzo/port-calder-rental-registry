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

/**
 * Shows an API date such as "2026-11-20" as "Nov 20, 2026".
 * It never calls new Date("YYYY-MM-DD"), which reads the text as UTC and can show the day before.
 */
export function formatDate(isoDate: string): string {
  const [year, month, day] = isoDate.split("-").map(Number);
  const utcDate = new Date(Date.UTC(year, month - 1, day));
  return new Intl.DateTimeFormat("en-US", { dateStyle: "medium", timeZone: "UTC" }).format(utcDate);
}

/** "1 unit" or "4 units". */
export function pluralize(count: number, singular: string): string {
  return `${count} ${count === 1 ? singular : `${singular}s`}`;
}

/** The years a unit is charged for: "2026–2027" for several, "2027" for one, "None yet" when there are no fees. */
export function formatYearCoverage(years: number[]): string {
  if (years.length === 0) {
    return "None yet";
  }
  const first = Math.min(...years);
  const last = Math.max(...years);
  return first === last ? String(first) : `${first}–${last}`;
}

/** Like formatMoney, but without ".00" when there are no cents: "$250" and "$262", yet "$149.89" keeps its cents. */
export function formatMoneyShort(value: string): string {
  return formatMoney(value).replace(/\.00$/, "");
}
