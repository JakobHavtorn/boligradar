import type { House } from "./api";
import { formatNumber } from "./format";
import { texts } from "./texts";

/** Each garage and carport, with what the fields and the reading say about it. */
export function ParkingSection({ house: { covered_parking: all } }: { house: House }) {
  if (all.length === 0) return null;
  const words = texts().home.parking;
  const apart = all.some((one) => one.is_stated) && all.some((one) => !one.is_stated);
  return (
    <section aria-labelledby="parking">
      <h3 id="parking">{words.title}</h3>
      <table className="lines facts">
        <tbody>
          {all.map(({ kind, area, is_stated: isStated, facts }, index) => (
            <tr key={index}>
              <th scope="row">
                {kind === "garage" ? words.garage : words.carport}
                {!isStated && <small>{words.onlyText}</small>}
                {[
                  ...new Set(
                    facts.flatMap((fact) => fact.evidence.flatMap((one) => (one.quote ? [one.quote] : []))),
                  ),
                ].map((quote) => (
                  <q key={quote} lang="da">
                    {quote}
                  </q>
                ))}
              </th>
              <td>
                {area === null ? (
                  <span className="unknown">{words.areaNotKnown}</span>
                ) : (
                  `${formatNumber(area)} m²`
                )}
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
          <small>{words.apart}</small>
        </p>
      )}
    </section>
  );
}

function describe(key: string, value: string | number | boolean): string {
  const words = texts().home.parking;
  if (key === "cars") return words.cars(value as number);
  if (key === "ev_charger") return value ? words.charger.yes : words.charger.no;
  const place = words.places[value as keyof typeof words.places];
  return place ?? String(value);
}
