import type { Field, House } from "./api";
import { FieldValue } from "./FieldValue";
import { formatDate, SOURCE_NAMES } from "./format";

/** Every field of a home, with where its value comes from and since when. */
export function FieldTable({ house, fields }: { house: House; fields: Map<string, Field> }) {
  return (
    <section>
      <h2>All values</h2>
      <table className="lines">
        <tbody>
          {[...fields.values()].map((field) => (
            <tr key={field.key}>
              <th scope="row">
                {field.label}
                <small>{originOf(field, house)}</small>
              </th>
              <td>
                <FieldValue field={field} value={house.values[field.key]} isInWords />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <p>
        <small>
          We do not know yet where a garage or carport stands, or whether it is part of the house.
        </small>
      </p>
    </section>
  );
}

function originOf(field: Field, house: House): string {
  const since = house.stated_since[field.key];
  if (since)
    return `${SOURCE_NAMES[house.listing.source] ?? house.listing.source}, read ${formatDate(since)}`;
  if ((house.values[field.key] ?? null) === null) return "";
  if (field.key === "own_rating") return "The average of your ratings";
  return field.is_estimate ? "Our estimate of today" : "Calculated today from the listing";
}
