import type { Field, House } from "./api";
import { FieldValue } from "./FieldValue";
import { OtherValues, tellerOf } from "./OtherValues";
import { formatDate } from "./format";

/** Every field of a home that more than its text can state, with where its value comes from and since when. */
export function FieldTable({ house, fields }: { house: House; fields: Map<string, Field> }) {
  const [applying, others] = [true, false].map((applies) =>
    [...fields.values()].filter(
      ({ key, only_in_text }) => !only_in_text && house.not_applicable.includes(key) !== applies,
    ),
  ) as [Field[], Field[]];
  // A plot has no building at all, and the costs say so. A long list of missing rooms would add nothing.
  const worthNaming = house.home_type === "plot" ? [] : others.filter((field) => !field.is_of_one_type);
  return (
    <section>
      <h2 id="fields">All values</h2>
      <table className="lines">
        <tbody>
          {applying.map((field) => (
            <tr key={field.key}>
              <th scope="row">
                {field.label}
                <small>{originOf(field, house)}</small>
              </th>
              <td>
                <FieldValue field={field} home={house} isInWords />
                <OtherValues field={field} house={house} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {worthNaming.length > 0 && (
        <p>
          <small>Does not apply to this home: {worthNaming.map(({ label }) => label).join("; ")}.</small>
        </p>
      )}
    </section>
  );
}

function originOf(field: Field, house: House): string {
  const stated = house.stated[field.key]?.[0];
  if (stated?.source === null) return `You said this on ${formatDate(stated.since)}`;
  if (stated) return `${tellerOf(stated)}, read ${formatDate(stated.since)}`;
  if ((house.values[field.key] ?? null) === null) return "";
  if (field.compared_with) return "Calculated today from the asking prices";
  if (field.key === "own_rating") return "The average of the newest rating of each person";
  if (field.key.endsWith("_distance")) return "Calculated from OpenStreetMap";
  return field.is_estimate ? "Our estimate of today" : "Calculated today from the listing";
}
