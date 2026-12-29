import type { Field, House } from "./api";
import { formatNumber } from "./format";
import { TripSection } from "./TripSection";
import { upperFirst, whyUnknown } from "./unknown";

interface Props {
  search: number;
  house: House;
  fields: Map<string, Field>;
}

/** The trips from this home, and the nearest place of each kind. */
export function NearSection({ search, house, fields }: Props) {
  const kinds = [...fields.values()].filter(({ key }) => key.endsWith("_distance"));
  if (kinds.length === 0) return null;
  return (
    <section aria-labelledby="near">
      <h2 id="near">Places and trips</h2>
      <TripSection search={search} house={house} />
      {house.travel && <h3>The nearest places</h3>}
      <table className="lines">
        <tbody>
          {kinds.map((field) => {
            const place = house.near.find((one) => one.field === field.key);
            return (
              <tr key={field.key}>
                <th scope="row">
                  {upperFirst(field.label.replace("Distance to ", ""))}
                  {place?.name && <small>{place.name}</small>}
                </th>
                <td>
                  {place ? (
                    <>
                      {formatNumber(place.km)} km
                      <small>{describeWay(place)}</small>
                      {place.ferry && <small>With a ferry. The wait is not counted.</small>}
                    </>
                  ) : (
                    <span className="unknown">{upperFirst(whyUnknown(field, house, fields))}</span>
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p>
        <small>
          From OpenStreetMap, which volunteers make. So a place can be missing or closed. A school near the
          home is not always the school of its district.
        </small>
      </p>
    </section>
  );
}

function describeWay({ km, walk, bike }: House["near"][number]): string {
  if (walk === null) return km === 0 ? "the home lies in it" : "in a straight line";
  const byBike = bike === null ? "" : `, ${minutes(bike)} by bike`;
  return `${minutes(walk)} on foot${byBike}`;
}

const minutes = (value: number) => `${Math.max(1, Math.round(value))} min`;
