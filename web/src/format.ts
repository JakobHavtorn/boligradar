import type { Field, HomeType, Value } from "./api";
import { currentLanguage } from "./language";
import { texts } from "./texts";

const grouped = new Intl.NumberFormat("da-DK", { maximumFractionDigits: 2 });
const ungrouped = new Intl.NumberFormat("da-DK", { maximumFractionDigits: 2, useGrouping: false });

/** A number in Danish format. A year has no separators. */
export const formatNumber = (value: number, unit = "") =>
  (unit === "year" ? ungrouped : grouped).format(value);

/** In the order of the alphabet, for a menu. */
export const byLabel = <T extends { label: string }>(entries: Iterable<T>): T[] =>
  [...entries].sort((a, b) => compareText(a.label, b.label));

/** The unit to show after a number. A year needs none. */
export const shownUnit = (unit: string) => (unit === "year" ? "" : unit);

/** The lowest number that the user can enter. A percentage can be below other homes, and nothing costs less than 0. */
export const leastOf = (field: Pick<Field, "unit">) => (field.unit === "%" ? -100 : 0);

export function formatValue(field: Pick<Field, "unit">, value: Value): string {
  if (typeof value === "boolean") return value ? texts().yes : texts().no;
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

/** All types, in the order in which the page shows them. */
export const HOME_TYPES: HomeType[] = [
  "house",
  "terraced_house",
  "apartment",
  "holiday_home",
  "cooperative_home",
  "plot",
];

/** Sources by the name that they use themselves. */
export const sourceName = (source: string) => (source === "invented" ? texts().inventedSource : source);

/** The locale of dates and lists. Numbers keep the Danish format in both languages. */
const LOCALES = { en: "en-GB", da: "da-DK" } as const;

const formatters = (locale: string) => ({
  day: new Intl.DateTimeFormat(locale, { day: "numeric", month: "short", year: "numeric" }),
  moment: new Intl.DateTimeFormat(locale, {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  }),
  and: new Intl.ListFormat(locale, { type: "conjunction" }),
  or: new Intl.ListFormat(locale, { type: "disjunction" }),
});

const BY_LANGUAGE = { en: formatters(LOCALES.en), da: formatters(LOCALES.da) };
const formatter = () => BY_LANGUAGE[currentLanguage()];

export const formatMoment = (time: string) => formatter().moment.format(new Date(time));

export const formatDate = (date: string) => formatter().day.format(new Date(date));

/** "a, b and c" in the language of the page, or "a, b or c". */
export const formatList = (items: string[], kind: "and" | "or" = "and") => formatter()[kind].format(items);

/** In the order of the alphabet of the language of the page. */
export const compareText = (one: string, other: string) =>
  one.localeCompare(other, LOCALES[currentLanguage()], { sensitivity: "base" });

/** The size of a file. */
/** A size on the disk: in MB below 1 GB, and in GB with one decimal above. */
export const formatSize = (bytes: number) =>
  bytes < 1e9
    ? `${formatNumber(Math.round(bytes / 1e6))} MB`
    : `${formatNumber(Math.round(bytes / 1e8) / 10)} GB`;
