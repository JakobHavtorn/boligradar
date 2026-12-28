import type { Field, House } from "./api";
import { ASKING_PRICES } from "./comparison";
import { FieldValue } from "./FieldValue";
import { formatValue } from "./format";
import { upperFirst } from "./unknown";

interface Props {
  house: House;
  fields: Map<string, Field>;
  onOpen: (home: number) => void;
}

/** How the price per m² lies beside other homes, and which homes these are. */
export function ComparisonSection({ house, fields, onOpen }: Props) {
  const compared = [...fields.values()].filter((field) => field.compared_with !== null);
  if (compared.length === 0) return null;
  return (
    <section>
      <h2 id="similar">The price beside other homes</h2>
      {compared.map((field) => (
        <div key={field.key}>
          <p className="beside-others">
            <FieldValue field={field} home={house} fields={fields} isInWords />
          </p>
          <small>{field.note}</small>
          <Neighbours house={house} field={field} fields={fields} onOpen={onOpen} />
        </div>
      ))}
      <small>{ASKING_PRICES}</small>
    </section>
  );
}

function Neighbours({ house, field, fields, onOpen }: Props & { field: Field }) {
  const homes = house.neighbours[field.key] ?? [];
  const [area, price] = (
    house.home_type === "plot" ? ["plot_size", "plot_price_per_m2"] : ["living_area", "price_per_m2"]
  ).map((key) => fields.get(key));
  if (homes.length === 0 || !area || !price) return null;
  return (
    <details>
      <summary>{homes.length === 1 ? "Show the home" : `Show the ${homes.length} homes`}</summary>
      <table className="lines">
        <thead className="visually-hidden">
          <tr>
            <th>Home</th>
            <th>{upperFirst(area.label)}</th>
            <th>{price.label}</th>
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
  );
}
