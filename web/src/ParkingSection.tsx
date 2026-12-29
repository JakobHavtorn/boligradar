import type { House } from "./api";
import { formatNumber } from "./format";

const PLACES: Record<string, string> = {
  integrated: "inside the house",
  attached: "shares a wall with the house",
  freestanding: "stands alone",
};

/** Each garage and carport, with what the fields and the text say about it. */
export function ParkingSection({ house: { covered_parking: all } }: { house: House }) {
  if (all.length === 0) return null;
  const apart = all.some((one) => one.is_stated) && all.some((one) => !one.is_stated);
  return (
    <section aria-labelledby="parking">
      <h3 id="parking">Garages and carports</h3>
      <table className="lines facts">
        <tbody>
          {all.map(({ kind, area, is_stated: isStated, facts }, index) => (
            <tr key={index}>
              <th scope="row">
                {kind === "garage" ? "Garage" : "Carport"}
                {!isStated && <small>Only the text names it</small>}
                {[...new Set(facts.map(({ quote }) => quote))].map((quote) => (
                  <q key={quote} lang="da">
                    {quote}
                  </q>
                ))}
              </th>
              <td>
                {area === null ? <span className="unknown">area not known</span> : `${formatNumber(area)} m²`}
                {facts.slice(1).map((fact) => (
                  <small key={fact.key}>
                    <span className="read">{describe(fact.key, fact.value)}</span>
                  </small>
                ))}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {apart && (
        <p>
          <small>
            The text and the listing do not name the same number of them, so one can be here twice.
          </small>
        </p>
      )}
    </section>
  );
}

function describe(key: string, value: string | number | boolean): string {
  if (key === "cars") return value === 1 ? "room for 1 car" : `room for ${value} cars`;
  if (key === "ev_charger") return value ? "with a charger for a car" : "no charger for a car";
  return PLACES[String(value)] ?? String(value);
}
