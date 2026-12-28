import type { Field, Home } from "./api";
import { whyNotCompared } from "./comparison";

/** What we did to find this fact. A fact table can leave out what the text or a photo shows. */
export function readState(
  home: Pick<Home, "is_read" | "unreadable" | "checked">,
  key: string,
  field?: Field,
): string {
  const register = field?.register_part;
  if (register && !home.checked.includes(register)) return "not checked yet";
  if (register) return register === "noise" ? "not mapped here" : "not in the register";
  if (!home.is_read) return "not read yet";
  return home.unreadable.includes(key) ? "could not be read" : "not found";
}

/** These fields by name, with the reason why they are unknown, such as "price and rooms, not found". */
export function missingFields(keys: string[], home: Home, fields: Map<string, Field>): string {
  const names = new Map<string, string[]>();
  for (const key of keys) {
    const state = readState(home, key, fields.get(key));
    names.set(state, [...(names.get(state) ?? []), lowerFirst(fields.get(key)?.label ?? key)]);
  }
  return [...names].map(([state, labels]) => `${labels.join(" and ")}, ${state}`).join("; ");
}

/** Why the value of this field is unknown. It claims no more than we know. */
export function whyUnknown(field: Field, home: Home, fields: Map<string, Field>): string {
  if (field.key === "own_rating") return "not rated";
  const reason = home.reasons[field.key];
  if (reason) return reason;
  const notCompared = whyNotCompared(field, home);
  if (notCompared) return notCompared;
  const missing = field.needs.filter(
    (key) => (home.values[key] ?? null) === null && !home.not_applicable.includes(key),
  );
  if (missing.length === 0 && field.is_estimate) return "we cannot estimate it";
  return missing.length === 0
    ? readState(home, field.key, field)
    : `needs ${missingFields(missing, home, fields)}`;
}

/** Why a part of the monthly cost has no amount. `needs` is the field that the amount comes from. */
export function whyNoAmount(needs: string | null, home: Home, fields: Map<string, Field>): string {
  const field = fields.get(needs ?? "");
  return field ? whyUnknown(field, home, fields) : readState(home, needs ?? "");
}

export const upperFirst = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);
export const lowerFirst = (text: string) => text.charAt(0).toLowerCase() + text.slice(1);
