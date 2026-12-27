import type { Field, Home } from "./api";

export const ASKING_PRICES = "These are asking prices of homes for sale now, not what homes were sold for.";

/** The homes that the price is compared with, such as "14 similar homes nearby" or "42 homes in 8000". */
function othersOf(field: Field, home: Home, count: number | null): string {
  const isOfApartments = field.compared_with === "postcode" && home.home_type === "apartment";
  const noun = `${isOfApartments ? "apartment" : "home"}${count === 1 ? "" : "s"}`;
  const words = field.compared_with === "similar" ? `similar ${noun} nearby` : `${noun} in ${home.postcode}`;
  return count === null ? words : `${count} ${words}`;
}

const countOf = (field: Field, home: Home) => home.comparisons[field.key]?.others ?? 0;

/** The distance alone, such as "9% below". It is a plain statement, and never says that a price is good. */
export const distance = (percent: number) =>
  percent === 0 ? "the same" : `${Math.abs(percent)}% ${percent < 0 ? "below" : "above"}`;

/** Such as "9% below 14 similar homes nearby". */
export const besideOthers = (field: Field, home: Home, percent: number) =>
  `${distance(percent)}${percent === 0 ? " as" : ""} ${othersOf(field, home, countOf(field, home))}`;

export const countOthers = (field: Field, home: Home) => {
  const count = countOf(field, home);
  return `${count} ${count === 1 ? "home" : "homes"}`;
};

/** Why there is no comparison. `null` when a value of the home itself is missing. */
export function whyNotCompared(field: Field, home: Home): string | null {
  const gap = home.comparisons[field.key]?.gap;
  if (gap === "no_place") return "we do not know where the home is";
  if (gap === "too_few") {
    return `too few ${othersOf(field, home, null)} to compare (${countOf(field, home)})`;
  }
  return null;
}
