import type { Field, Search } from "./api";

/** The fields by key. Without heating in the monthly cost of a search, its name says so. */
export function fieldsFor(fields: Field[], search: Search | undefined): Map<string, Field> {
  const all = new Map(fields.map((field) => [field.key, field]));
  const monthly = all.get("monthly_cost");
  if (monthly && search && !search.budget.counts_heating) {
    const needs = monthly.needs.filter((key) => key !== "heating");
    all.set(monthly.key, { ...monthly, label: `${monthly.label} without heating`, needs });
  }
  return all;
}
