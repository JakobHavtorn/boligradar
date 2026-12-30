import type { House } from "./api";
import { formatDate, formatNumber, sourceName } from "./format";
import { texts } from "./texts";

/** The prices since we first saw the home. The newest is on top. */
export function PriceHistory({ house }: { house: House }) {
  const lines = house.prices.map((point, index) => ({
    ...point,
    what: describe(house.prices[index - 1], point),
  }));
  return (
    <section>
      <h3>Price history</h3>
      <table className="lines">
        <tbody>
          {lines.reverse().map(({ since, price, what }) => (
            <tr key={`${since} ${what}`}>
              <th scope="row">
                {formatDate(since)}
                <small>{what}</small>
              </th>
              <td>
                {price === null ? <span className="unknown">unknown</span> : `${formatNumber(price)} kr.`}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

type Point = House["prices"][number];

function describe(before: Point | undefined, now: Point): string {
  if (!before) return "First seen";
  if (before.status !== now.status) {
    return now.status === "for_sale" ? "For sale again" : (texts().statuses[now.status] ?? now.status);
  }
  if (now.change !== null)
    return `${now.change < 0 ? "Down" : "Up"} ${formatNumber(Math.abs(now.change))} kr.`;
  // Two sources can state different prices. Nobody changed the price then.
  if (now.source !== null && now.source !== before.source) return `According to ${sourceName(now.source)}`;
  return "The listing changed";
}
