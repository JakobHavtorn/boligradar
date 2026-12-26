import type { House } from "./api";
import { formatDate, formatNumber, STATUS_NAMES } from "./format";

/** The prices since we first saw the home. The newest is on top. */
export function PriceHistory({ house }: { house: House }) {
  const lines = house.prices.map(({ since, price, status }, index) => {
    const before = house.prices[index - 1];
    return { since, price, what: describe(before, { price, status }) };
  });
  return (
    <section>
      <h2>Price history</h2>
      <table className="lines">
        <tbody>
          {lines.reverse().map(({ since, price, what }) => (
            <tr key={`${since} ${what}`}>
              <th scope="row">
                {formatDate(since)}
                <small>{what}</small>
              </th>
              <td>
                {price === null ? <span className="unknown">not stated</span> : `${formatNumber(price)} kr.`}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

type Point = Pick<House["prices"][number], "price" | "status">;

function describe(before: Point | undefined, now: Point): string {
  if (!before) return "First seen";
  if (before.status !== now.status) {
    return now.status === "for_sale" ? "For sale again" : (STATUS_NAMES[now.status] ?? now.status);
  }
  if (before.price === null || now.price === null) return "The listing changed";
  const by = now.price - before.price;
  return `${by < 0 ? "Down" : "Up"} ${formatNumber(Math.abs(by))} kr.`;
}
