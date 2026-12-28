import type { Field, House, Stated } from "./api";
import { formatDate, formatValue, sourceName } from "./format";

/** What other sources say, when they do not agree with the value that counts. */
export function OtherValues({ field, house }: { field: Field; house: House }) {
  const others = house.stated[field.key]?.slice(1) ?? [];
  return others.map((one) => (
    <small className="other-value" key={`${one.source} ${one.is_from_text}`}>
      {`${tellerOf(one)} says ${formatValue(field, one.value)}, read ${formatDate(one.since)}`}
    </small>
  ));
}

/** Who states a value. */
export function tellerOf({ source, is_from_text }: Stated): string {
  if (source === null) return "You";
  return is_from_text ? `The text of ${sourceName(source)}` : sourceName(source);
}
