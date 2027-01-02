import type { Amount, Field, Home, House } from "./api";
import { texts } from "./texts";

/** Why the value of this field is unknown. The server says so, for the page and the assistant alike. */
export const whyUnknown = (field: Pick<Field, "key">, home: Pick<Home, "reasons">): string =>
  home.reasons[field.key] ?? texts().home.reasons.notFound;

/** These fields by name, with the reason why they are unknown, such as "price and rooms, not found". */
export const missingFields = (keys: string[], home: Home, fields: Map<string, Field>): string =>
  [...unknownByReason(keys, home, fields)]
    .map(([reason, labels]) => `${labels.join(" and ")}, ${reason}`)
    .join("; ");

/** The names of these fields for each reason why they are unknown. */
export function unknownByReason(keys: string[], home: Home, fields: Map<string, Field>) {
  const names = new Map<string, string[]>();
  for (const key of keys) {
    const reason = whyUnknown({ key }, home);
    names.set(reason, [...(names.get(reason) ?? []), lowerFirst(fields.get(key)?.label ?? key)]);
  }
  return names;
}

/** Why no register says anything about a home. */
export const notFoundInRegister = () => texts().home.notCheckedRegister;

/** The assessments show the rating, and the garage and the carport have a line each. */
const SHOWN_ELSEWHERE = ["own_rating", "covered_parking_area"];

/** Whether a field says how the home itself is, and needs a line of its own. */
export const isFactOfHome = ({ key, group }: Pick<Field, "key" | "group">) =>
  (group === "home" || group === "condition") && !SHOWN_ELSEWHERE.includes(key);

/** Why a part of the monthly cost has no amount. A cost that is in no listing says so itself. */
export const whyNoAmount = (
  { needs, why_unknown }: Pick<Amount, "needs" | "why_unknown">,
  home: Home,
): string =>
  why_unknown ||
  (home.reasons[needs ?? ""] ??
    (home.is_read ? texts().home.reasons.notFound : texts().home.reasons.notReadYet));

export const upperFirst = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);
/** Whether the home shares its building and plot with others. */
export const isShared = ({ home_type: type }: Pick<House, "home_type">) =>
  type === "apartment" || type === "cooperative_home";

export const lowerFirst = (text: string) => text.charAt(0).toLowerCase() + text.slice(1);
