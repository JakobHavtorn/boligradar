import type { Field, HomeType, IfUnknown, LoanType, Op, Value } from "./api";

const grouped = new Intl.NumberFormat("da-DK", { maximumFractionDigits: 2 });
const ungrouped = new Intl.NumberFormat("da-DK", { maximumFractionDigits: 2, useGrouping: false });

/** A number in Danish format. A year has no separators. */
export const formatNumber = (value: number, unit = "") =>
  (unit === "year" ? ungrouped : grouped).format(value);

/** In the order of the alphabet, for a menu. */
export const byLabel = <T extends { label: string }>(entries: Iterable<T>): T[] =>
  [...entries].sort((a, b) => a.label.localeCompare(b.label, "en", { sensitivity: "base" }));

/** The unit to show after a number. A year needs none. */
export const shownUnit = (unit: string) => (unit === "year" ? "" : unit);

/** The lowest number that the user can enter. A percentage can be below other homes, and nothing costs less than 0. */
export const leastOf = (field: Pick<Field, "unit">) => (field.unit === "%" ? -100 : 0);

export function formatValue(field: Pick<Field, "unit">, value: Value): string {
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (typeof value === "string") return value;
  const space = field.unit === "%" ? "" : " ";
  return `${formatNumber(value, field.unit)}${space}${shownUnit(field.unit)}`.trim();
}

/**
 * Reads a number as people type it: `3000000`, `3.000.000`, `3 000 000` or `4,5`.
 * A single point is a decimal point when `decimals` is true, or when it cannot be a thousands separator.
 */
export function parseNumber(text: string, decimals = false): number | null {
  const typed = text.replace(/\s/g, "");
  const hasThousands =
    /^-?\d{1,3}(\.\d{3})+(,\d+)?$/.test(typed) && !(decimals && /^-?\d+\.\d+$/.test(typed));
  const plain = (hasThousands ? typed.replaceAll(".", "") : typed).replace(",", ".");
  return /^-?\d+(\.\d+)?$/.test(plain) ? Number(plain) : null;
}

export const HOME_TYPE_NAMES: Record<HomeType, string> = {
  house: "House",
  terraced_house: "Terraced house",
  apartment: "Apartment",
  holiday_home: "Holiday home",
  cooperative_home: "Cooperative home",
  plot: "Plot",
};

/** All types, in the order in which the page shows them. */
export const HOME_TYPES = Object.keys(HOME_TYPE_NAMES) as HomeType[];

export const OP_NAMES: Record<Op, string> = {
  "<=": "at most",
  ">=": "at least",
  "=": "exactly",
  in: "one of",
  not_in: "none of",
};

/** Sources by the name that they use themselves. */
const SOURCE_NAMES: Partial<Record<string, string>> = { invented: "Invented source" };

export const sourceName = (source: string) => SOURCE_NAMES[source] ?? source;

export const STATUS_NAMES: Partial<Record<string, string>> = {
  for_sale: "For sale",
  sold: "Sold",
  gone: "No longer for sale",
};

export const LOAN_TYPE_NAMES: Record<LoanType, string> = {
  fixed: "Fixed rate",
  f5: "F5",
  f3: "F3",
  f1: "F1",
};

const day = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric" });

const moment = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "short",
  hour: "2-digit",
  minute: "2-digit",
});

export const formatMoment = (time: string) => moment.format(new Date(time));

export const formatDate = (date: string) => day.format(new Date(date));

export const IF_UNKNOWN_NAMES: Record<IfUnknown, string> = {
  flag: "show with a mark",
  keep: "show",
  exclude: "hide",
};

/** The size of a file. */
export const formatSize = (bytes: number) => `${formatNumber(Math.round(bytes / 1e6))} MB`;
