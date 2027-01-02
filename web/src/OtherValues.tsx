import type { Field, House, Stated } from "./api";
import { formatDate, formatValue, sourceName } from "./format";
import { texts } from "./texts";

/** What other sources say, when they do not agree with the value that counts. */
export function OtherValues({ field, house }: { field: Field; house: House }) {
  const others = house.stated[field.key]?.slice(1) ?? [];
  return others.map((one) => (
    <small className="other-value" key={`${one.source} ${one.model_found_it_in}`}>
      {texts().home.teller.says(tellerOf(one), formatValue(field, one.value), formatDate(one.since))}
    </small>
  ));
}

/** Who states a value. */
export function tellerOf({ source, model_found_it_in: place }: Stated): string {
  const words = texts().home.teller;
  if (source === null) return words.you;
  return place ? words.of(place, sourceName(source)) : sourceName(source);
}
