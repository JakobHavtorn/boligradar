import type { Field, House } from "./api";
import { FieldValue } from "./FieldValue";
import { OtherValues } from "./OtherValues";
import { formatDate, formatNumber, sourceName } from "./format";

/** Every field of a home, with where its value comes from and since when. */
export function FieldTable({ house, fields }: { house: House; fields: Map<string, Field> }) {
  const [applying, others] = [true, false].map((applies) =>
    [...fields.values()].filter(({ key }) => house.not_applicable.includes(key) !== applies),
  ) as [Field[], Field[]];
  return (
    <section>
      <h2>All values</h2>
      <table className="lines">
        <tbody>
          {applying.map((field) => (
            <tr key={field.key}>
              <th scope="row">
                {field.label}
                <small>{originOf(field, house)}</small>
              </th>
              <td>
                <FieldValue field={field} home={house} fields={fields} isInWords />
                {parkingParts(field, house)}
                <OtherValues field={field} house={house} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {others.length > 0 && (
        <p>
          <small>Does not apply to this home: {others.map(({ label }) => label).join("; ")}.</small>
        </p>
      )}
      <p>
        <small>
          We do not know yet where a garage or carport stands, or whether it is part of the house.
        </small>
      </p>
    </section>
  );
}

/** The area of each one, when a home has several garages or several carports. */
function parkingParts(field: Field, house: House): string {
  const own = house.covered_parking.filter(({ kind }) => field.key === `${kind}_area`);
  if (own.length < 2) return "";
  return ` (${own.map(({ area }) => (area === null ? "?" : formatNumber(area))).join(" + ")})`;
}

function originOf(field: Field, house: House): string {
  const stated = house.stated[field.key]?.[0];
  if (stated) return `${sourceName(stated.source)}, read ${formatDate(stated.since)}`;
  if ((house.values[field.key] ?? null) === null) return "";
  if (field.compared_with) return "Calculated today from the asking prices";
  if (field.key === "own_rating") return "The average of your ratings";
  if (field.key.endsWith("_distance")) return "Calculated from OpenStreetMap";
  return field.is_estimate ? "Our estimate of today" : "Calculated today from the listing";
}
