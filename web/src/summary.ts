import type { Field, Limit, Search, Wish } from "./api";
import { formatList, formatNumber, formatValue, HOME_TYPES } from "./format";
import { texts, write } from "./texts";

/** The search in a few short parts, for the line above the list. */
export function sumUp(search: Search, fields: Map<string, Field>): string[] {
  const said = texts().list.summary;
  const types = formatList(
    HOME_TYPES.filter((type) => search.home_types.includes(type)).map((type) => texts().homeTypes[type]),
    "or",
  );
  const regions = search.regions.length
    ? formatList(search.regions.map((region) => region.name))
    : said.everyRegion;
  const limits = search.must.flatMap((limit) => describeLimit(limit, fields) ?? []);
  const { cash, max_loan, max_monthly_cost, counts_heating } = search.budget;
  const budget = [
    cash && said.cash(formatNumber(cash)),
    max_loan && said.loanAtMost(formatNumber(max_loan)),
    max_monthly_cost && said.perMonth(formatNumber(max_monthly_cost), counts_heating),
  ].filter((part) => typeof part === "string");
  const trips = search.travel.trips.length;
  const travel = trips ? [said.trips(trips)] : [];
  const count = search.wishes.length;
  const wishes = count ? [said.wishes(count)] : [];
  return [said.in(types, regions), ...budget, ...travel, ...limits, ...wishes];
}

export function describeLimit(limit: Limit, fields: Map<string, Field>): string | null {
  const field = fields.get(limit.field);
  const { value } = limit;
  if (!field || value === null || (Array.isArray(value) && value.length === 0)) return null;
  const label = write(field.label).toLowerCase();
  if (Array.isArray(value)) return `${label} ${texts().ops[limit.op]} ${value.join(", ")}`;
  if (typeof value === "boolean") return `${label}: ${formatValue(field, value).toLowerCase()}`;
  return `${label} ${texts().ops[limit.op]} ${formatValue(field, value)}`;
}

/** A wish in a few words, such as "distance to station: best at 0.5 km, no points at 2 km". */
export function describeWish(wish: Wish, fields: Map<string, Field>): string | null {
  const field = fields.get(wish.field);
  if (!field) return null;
  const label = write(field.label).toLowerCase();
  const said = texts().list.summary;
  const { value, ideal, worst, good } = wish;
  if (Array.isArray(value)) {
    const partly = Object.entries(wish.partly).map(([option, share]) => said.partly(option, share));
    const full = value.length > 0 ? [`${texts().ops[wish.op]} ${value.join(", ")}`] : [];
    return `${label} ${[...full, ...partly].join(", ")}`;
  }
  if (value !== null) return `${label}: ${formatValue(field, value).toLowerCase()}`;
  if (good) return `${label}: ${said.range(formatValue(field, good[0]), formatValue(field, good[1]))}`;
  if (ideal === null || worst === null) return null;
  return `${label}: ${said.bestAt(formatValue(field, ideal))}, ${said.noPoints(formatValue(field, worst))}`;
}
