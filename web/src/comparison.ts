import type { Field, Home } from "./api";
import { texts } from "./texts";

/** What the page says about asking prices. */
export const askingPrices = () => texts().home.comparison.askingPrices;

/** The homes that the price is compared with, such as "14 similar homes nearby" or "42 homes in 8000". */
function othersOf(field: Field, home: Home, count: number | null): string {
  const words = texts().home.comparison;
  const noun = count === 1 ? words.nouns[home.home_type].one : words.nouns[home.home_type].more;
  const named =
    field.compared_with === "similar" ? words.similarNearby(noun) : words.inPostcode(noun, home.postcode);
  return count === null ? named : `${count} ${named}`;
}

const countOf = (field: Field, home: Home) => home.comparisons[field.key]?.others ?? 0;

/** The distance alone, such as "9% below". It is a plain statement, and never says that a price is good. */
export const distance = (percent: number) => texts().home.comparison.distance(percent);

/** Such as "9% below 14 similar homes nearby". */
export const besideOthers = (field: Field, home: Home, percent: number) => {
  const words = texts().home.comparison;
  return `${distance(percent)}${percent === 0 ? words.as : ""} ${othersOf(field, home, countOf(field, home))}`;
};

export const countOthers = (field: Field, home: Home) => texts().home.comparison.others(countOf(field, home));
