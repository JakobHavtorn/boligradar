import { useState } from "react";

import type { Field } from "./api";
import { formatNumber, formatValue } from "./format";
import { histogramOf, medianOf } from "./histogram";

interface Props {
  /** The price per m² of each other home. */
  prices: number[];
  own: number;
  field: Field;
}

/** How many homes have each price per m², with marks for this home and for the median. */
export function PriceHistogram({ prices, own, field }: Props) {
  const [pointed, setPointed] = useState<number>();
  const { low, high, width, counts } = histogramOf(prices, [own]);
  const middle = medianOf(prices);
  const most = Math.max(...counts);
  const say = (value: number) => formatValue(field, Math.round(value));
  const place = (value: number) => {
    const share = (value - low) / (high - low);
    return { left: `${share * 100}%`, className: share > 0.6 ? "line to-the-left" : "line" };
  };
  const [mine, others] = [place(own), place(middle)];
  const summary = `${prices.length} homes, from ${say(Math.min(...prices))} to ${say(Math.max(...prices))}. The median is ${say(middle)}. This home is at ${say(own)}.`;
  return (
    <figure className="histogram">
      <div role="img" aria-label={summary} className="plot">
        <div className="bars">
          {counts.map((count, index) => (
            <span
              key={index}
              onMouseEnter={() => {
                setPointed(index);
              }}
              onMouseLeave={() => {
                setPointed(undefined);
              }}
            >
              <i style={{ height: `${(count / most) * 100}%` }} />
            </span>
          ))}
        </div>
        <span className={`${mine.className} own`} style={{ left: mine.left }}>
          <b>This home</b>
        </span>
        <span className={`${others.className} median`} style={{ left: others.left }}>
          <b>Median</b>
        </span>
      </div>
      <figcaption>
        <small>{formatNumber(low)}</small>
        <small>
          {pointed === undefined
            ? field.unit
            : `${formatNumber(low + pointed * width)} to ${formatNumber(low + (pointed + 1) * width)}: ${countOf(counts[pointed] ?? 0)}`}
        </small>
        <small>{formatNumber(high)}</small>
      </figcaption>
    </figure>
  );
}

const countOf = (count: number) => (count === 1 ? "1 home" : `${count} homes`);
