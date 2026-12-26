import type { Field, Home } from "./api";

/** What we did to find the facts of a home. A fact table can leave out what the text or a photo shows. */
export const readState = (home: Pick<Home, "is_read">) => (home.is_read ? "not found" : "not read yet");

/** Why the value of this field is unknown. It claims no more than we know. */
export function whyUnknown(field: Field, home: Home, fields: Map<string, Field>): string {
  if (field.key === "own_rating") return "not rated";
  const missing = field.needs.filter((key) => (home.values[key] ?? null) === null);
  if (missing.length === 0) return readState(home);
  const names = missing.map((key) => lowerFirst(fields.get(key)?.label ?? key));
  return `needs ${names.join(" and ")}, ${readState(home)}`;
}

export const upperFirst = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);
const lowerFirst = (text: string) => text.charAt(0).toLowerCase() + text.slice(1);
