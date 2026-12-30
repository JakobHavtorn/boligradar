import type { Field, Limit, Search, Wish } from "./api";
import { formatNumber, formatValue, HOME_TYPES } from "./format";
import { texts } from "./texts";

/** The search in a few short parts, for the line above the list. */
export function sumUp(search: Search, fields: Map<string, Field>): string[] {
  const types = HOME_TYPES.filter((type) => search.home_types.includes(type))
    .map((type) => texts().homeTypes[type])
    .join(" or ");
  const regions = search.regions.length
    ? search.regions.map((region) => region.name).join(" and ")
    : "every collected region";
  const limits = search.must.flatMap((limit) => describeLimit(limit, fields) ?? []);
  const { cash, max_loan, max_monthly_cost, counts_heating } = search.budget;
  const budget = [
    cash && `${formatNumber(cash)} kr. cash`,
    max_loan && `loan at most ${formatNumber(max_loan)} kr.`,
    max_monthly_cost &&
      `at most ${formatNumber(max_monthly_cost)} kr. per month${counts_heating ? "" : " without heating"}`,
  ].filter((part) => typeof part === "string");
  const trips = search.travel.trips.length;
  const travel = trips ? [`${trips} ${trips === 1 ? "trip" : "trips"}`] : [];
  const count = search.wishes.length;
  const wishes = count ? [`score from ${count} ${count === 1 ? "wish" : "wishes"}`] : [];
  return [`${types} in ${regions}`, ...budget, ...travel, ...limits, ...wishes];
}

export function describeLimit(limit: Limit, fields: Map<string, Field>): string | null {
  const field = fields.get(limit.field);
  const { value } = limit;
  if (!field || value === null || (Array.isArray(value) && value.length === 0)) return null;
  const label = field.label.toLowerCase();
  if (Array.isArray(value)) return `${label} ${texts().ops[limit.op]} ${value.join(", ")}`;
  if (typeof value === "boolean") return `${label}: ${formatValue(field, value).toLowerCase()}`;
  return `${label} ${texts().ops[limit.op]} ${formatValue(field, value)}`;
}

/** A wish in a few words, such as "distance to station: best at 0.5 km, no points at 2 km". */
export function describeWish(wish: Wish, fields: Map<string, Field>): string | null {
  const field = fields.get(wish.field);
  if (!field) return null;
  const label = field.label.toLowerCase();
  const { value, ideal, worst, good } = wish;
  if (Array.isArray(value)) {
    const partly = Object.entries(wish.partly).map(([option, share]) => `${option} for ${share}%`);
    const full = value.length > 0 ? [`${texts().ops[wish.op]} ${value.join(", ")}`] : [];
    return `${label} ${[...full, ...partly].join(", ")}`;
  }
  if (value !== null) return `${label}: ${formatValue(field, value).toLowerCase()}`;
  if (good) return `${label}: best from ${formatValue(field, good[0])} to ${formatValue(field, good[1])}`;
  if (ideal === null || worst === null) return null;
  return `${label}: best at ${formatValue(field, ideal)}, no points at ${formatValue(field, worst)}`;
}
