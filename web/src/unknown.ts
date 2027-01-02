import type { Amount, Field, Home, Sentence } from "./api";
import { texts, write } from "./texts";

const NOT_FOUND: Sentence = { key: "reason.not_found", values: [] };

/**
 * Why the value of this field is unknown. The server sends a key with its values, and the page writes it
 * in the language that the user chose.
 *
 * A calculation that lacks other fields names them, so it needs the fields of the page to name them well.
 */
export function whyUnknown(
  field: Pick<Field, "key">,
  home: Pick<Home, "reasons">,
  fields?: Map<string, Field>,
): string {
  const reason = home.reasons[field.key] ?? NOT_FOUND;
  if (reason.key === "reason.needs" && fields) return needsInWords(reason.values, home, fields);
  return write(reason);
}

/** Such as "needs price and rooms, not found; heating, not checked yet". */
function needsInWords(keys: string[], home: Pick<Home, "reasons">, fields: Map<string, Field>): string {
  const groups = new Map<string, string[]>();
  for (const key of keys) {
    const why = whyUnknown({ key }, home, fields);
    const label = lowerFirst(fieldLabel(key, fields));
    groups.set(why, [...(groups.get(why) ?? []), label]);
  }
  const parts = [...groups].map(([why, labels]) => `${labels.join(" and ")}, ${why}`);
  return write({ key: "reason.needs", values: [parts.join("; ")] });
}

/** The name of a field in the language of the page, or its key when the page has no such field. */
export const fieldLabel = (key: string, fields: Map<string, Field>): string =>
  write(fields.get(key)?.label ?? { key: "raw", values: [key] });

/** These fields by name, with the reason why they are unknown, such as "price and rooms, not found". */
export const missingFields = (keys: string[], home: Home, fields: Map<string, Field>): string =>
  [...unknownByReason(keys, home, fields)]
    .map(([reason, labels]) => `${labels.join(" and ")}, ${reason}`)
    .join("; ");

/** The names of these fields for each reason why they are unknown. */
export function unknownByReason(keys: string[], home: Home, fields: Map<string, Field>) {
  const names = new Map<string, string[]>();
  for (const key of keys) {
    const reason = whyUnknown({ key }, home, fields);
    names.set(reason, [...(names.get(reason) ?? []), lowerFirst(fieldLabel(key, fields))]);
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
): string => {
  if (why_unknown.key !== "empty") return write(why_unknown);
  const reason = home.reasons[needs ?? ""];
  if (reason) return write(reason);
  return write({ key: home.is_read ? "reason.not_found" : "reason.not_read_yet", values: [] });
};

/** Whether the text of a sentence says anything at all. */
export const hasWords = (sentence: { key: string }): boolean => sentence.key !== "empty";

export const upperFirst = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);
/** Whether the home shares its building and plot with others. */
export const isShared = ({ home_type: type }: Pick<Home, "home_type">) =>
  type === "apartment" || type === "cooperative_home";

export const lowerFirst = (text: string) => text.charAt(0).toLowerCase() + text.slice(1);
