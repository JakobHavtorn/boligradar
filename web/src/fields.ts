import type { Field, Search } from "./api";
import { texts, write } from "./texts";

/** They need trips, so without any they only stand in the way. */
const NEED_TRIPS = ["weekly_travel", "longest_trip"];

/** The fields by key, as they are for one search. */
export function fieldsFor(fields: Field[], search: Search | undefined): Map<string, Field> {
  const all = new Map(fields.map((field) => [field.key, field]));
  if (!search) return all;
  const monthly = all.get("monthly_cost");
  if (monthly && !search.budget.counts_heating) {
    const needs = monthly.needs.filter((key) => key !== "heating");
    all.set(monthly.key, {
      ...monthly,
      label: { key: "raw", values: [texts().withoutHeating(write(monthly.label))] },
      needs,
    });
  }
  if (search.travel.trips.length === 0) {
    const used = [...search.must, ...search.wishes, search.sort].map(({ field }) => field);
    for (const key of NEED_TRIPS) if (!used.includes(key)) all.delete(key);
  }
  return all;
}
