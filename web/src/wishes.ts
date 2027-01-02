import type { Field, Search, Wish } from "./api";
import { texts } from "./texts";

export const NORMAL_WEIGHT = 3;

/** The names of the four groups of wishes and scores, in the language of the page. */
export const groupNames = () => texts().home.groups;

/**
 * How well a number meets a wish, from 0 to 1. It draws the line in the chart while the user drags.
 * The score itself comes from the API, which has the same rule in `search/score.py`.
 */
export function pointsAt(wish: Wish, value: number): number {
  if (wish.good) {
    const [low, high] = wish.good;
    const [zeroLow, zeroHigh] = wish.zero ?? zerosOf(low, high);
    if (value >= low && value <= high) return 1;
    return value < low ? between(value, zeroLow, low) : between(value, zeroHigh, high);
  }
  return between(value, wish.worst ?? 0, wish.ideal ?? 0);
}

/** Where a good range falls to no points. Below zero, half and double have no meaning, so its width counts. */
const zerosOf = (low: number, high: number): [number, number] =>
  low < 0 ? [low - (high - low), high + (high - low)] : [low / 2, high * 2];

function between(value: number, zero: number, one: number): number {
  if (zero === one) return value === one ? 1 : 0;
  return Math.min(1, Math.max(0, (value - zero) / (one - zero)));
}

/** The corners of the line over a chart from `low` to `high`. */
export function pointsLine(wish: Wish, low: number, high: number): [value: number, height: number][] {
  const corners = wish.good
    ? [...(wish.zero ?? zerosOf(...wish.good)), ...wish.good]
    : [wish.ideal ?? 0, wish.worst ?? 0];
  const inside = corners.filter((corner) => corner > low && corner < high);
  return [low, ...inside, high].sort((a, b) => a - b).map((value) => [value, pointsAt(wish, value)]);
}

const EMPTY = { op: "=", value: null, partly: {}, ideal: null, worst: null, good: null, zero: null } as const;

/** Whether people want less of a number: of a cost, a distance or a travel time. */
export const isLessBetter = ({ group }: Field) => group === "costs" || group === "location";

/** A wish with a sensible start: less for a cost or a distance, more for other numbers, and "yes" for a yes/no field. */
export function newWish(field: Field): Wish {
  const wish: Wish = { ...EMPTY, field: field.key, weight: NORMAL_WEIGHT };
  if (field.kind === "yes_no") return { ...wish, value: true };
  if (field.kind === "category") return { ...wish, op: "in", value: [] };
  return { ...wish, ...asNumberWish(field) };
}

/** The percentage of the points that an option of a category gives. */
export function shareOf({ op, value, partly }: Wish, option: string): number {
  const isNamed = Array.isArray(value) && value.length > 0;
  const holds = isNamed && value.includes(option) === (op !== "not_in");
  return partly[option] ?? (holds ? 100 : 0);
}

/** The wish with another percentage for one option. It then names the options with full points. */
export function withShare(wish: Wish, options: string[], option: string, share: number): Wish {
  const shares = options.map((one) => [one, one === option ? share : shareOf(wish, one)] as const);
  return {
    ...wish,
    op: "in",
    value: shares.filter(([, points]) => points === 100).map(([one]) => one),
    partly: Object.fromEntries(shares.filter(([, points]) => points > 0 && points < 100)),
  };
}

const partOf = (field: Field, share: number) =>
  Number((Math.round((field.low + share * (field.high - field.low)) / field.step) * field.step).toFixed(6));

export function asNumberWish(field: Field): Pick<Wish, "ideal" | "worst" | "good" | "zero"> {
  const isShort = (field.high - field.low) / field.step <= 4;
  const [low, high] = isShort ? [field.low, field.high] : [partOf(field, 0.25), partOf(field, 0.75)];
  const isLess = isLessBetter(field);
  return { ideal: isLess ? low : high, worst: isLess ? high : low, good: null, zero: null };
}

export const asRangeWish = (field: Field): Pick<Wish, "ideal" | "worst" | "good" | "zero"> => ({
  ideal: null,
  worst: null,
  good: [partOf(field, 0.3), partOf(field, 0.6)],
  zero: null,
});

/** The search with other wishes. The first wish makes the list sort by score. */
export function withWishes(search: Search, wishes: Wish[]): Search {
  const isFirst = search.wishes.length === 0 && wishes.length > 0;
  const sort = isFirst ? { field: "score", descending: true } : search.sort;
  const isLast = wishes.length === 0 && ["score", "best_score"].includes(sort.field);
  return { ...search, wishes, sort: isLast ? { field: "price", descending: false } : sort };
}
