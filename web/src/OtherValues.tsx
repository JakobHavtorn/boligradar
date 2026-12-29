import type { Field, House, Stated } from "./api";
import { formatDate, formatValue, sourceName } from "./format";

/** What other sources say, when they do not agree with the value that counts. */
export function OtherValues({ field, house }: { field: Field; house: House }) {
  const others = house.stated[field.key]?.slice(1) ?? [];
  return others.map((one) => (
    <small className="other-value" key={`${one.source} ${one.model_found_it_in}`}>
      {`${tellerOf(one)} says ${formatValue(field, one.value)}, read ${formatDate(one.since)}`}
    </small>
  ));
}

/** Who states a value. */
export function tellerOf({ source, model_found_it_in: place }: Stated): string {
  if (source === null) return "You";
  return place ? `The ${place} of ${sourceName(source)}` : sourceName(source);
}
