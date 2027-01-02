import type { Field, House } from "./api";
import { FieldValue } from "./FieldValue";
import { formatValue } from "./format";
import { Help } from "./Help";
import { PriceHistogram } from "./PriceHistogram";
import { askingPrices } from "./comparison";
import { texts, write } from "./texts";
import { upperFirst } from "./unknown";

interface Props {
  house: House;
  fields: Map<string, Field>;
  onOpen: (home: number) => void;
}

/** How the price per m² lies beside similar homes nearby, and which homes these are. */
export function ComparisonSection({ house, fields, onOpen }: Props) {
  const field = [...fields.values()].find((one) => one.compared_with === "similar");
  if (!field || house.not_applicable.includes(field.key)) return null;
  const words = texts().home.comparison;
  const homes = house.neighbours[field.key] ?? [];
  const [area, price] = (
    house.home_type === "plot" ? ["plot_size", "plot_price_per_m2"] : ["living_area", "price_per_m2"]
  ).map((key) => fields.get(key));
  const own = price && house.values[price.key];
  return (
    <section aria-labelledby="similar">
      <h3 id="similar">
        {words.besideSimilar}
        <Help of="similar homes">{write(field.note)}</Help>
      </h3>
      <p className="beside-others">
        <FieldValue field={field} home={house} isInWords />
      </p>
      {price && typeof own === "number" && homes.length > 1 && (
        <PriceHistogram prices={homes.map((home) => home.price_per_m2)} own={own} field={price} />
      )}
      <small>{askingPrices()}</small>
      {homes.length > 0 && area && price && (
        <details>
          <summary>{homes.length === 1 ? words.showOne : words.showMany(homes.length)}</summary>
          <table className="lines">
            <thead className="visually-hidden">
              <tr>
                <th>{words.home}</th>
                <th>{upperFirst(write(area.label))}</th>
                <th>{write(price.label)}</th>
              </tr>
            </thead>
            <tbody>
              {homes.map((home) => (
                <tr key={home.id}>
                  <th scope="row">
                    <button
                      className="link"
                      onClick={() => {
                        onOpen(home.id);
                      }}
                    >
                      {home.street}
                    </button>
                  </th>
                  <td>{formatValue(area, home.area)}</td>
                  <td>{formatValue(price, home.price_per_m2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </details>
      )}
    </section>
  );
}
