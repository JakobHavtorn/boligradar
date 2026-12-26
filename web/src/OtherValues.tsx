import type { Field, House } from "./api";
import { formatDate, formatValue, sourceName } from "./format";

/** What other sources say, when they do not agree with the value that counts. */
export function OtherValues({ field, house }: { field: Field; house: House }) {
  const others = house.stated[field.key]?.slice(1) ?? [];
  return others.map(({ source, value, since }) => (
    <small className="other-value" key={`${source} ${since}`}>
      {`${sourceName(source)} says ${formatValue(field, value)}, read ${formatDate(since)}`}
    </small>
  ));
}
