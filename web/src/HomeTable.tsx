import { useRef, useState, type KeyboardEvent } from "react";

import type { Home } from "./api";
import { formatArea, formatKroner, formatNumber, HOME_TYPE_NAMES } from "./format";
import { useShortcuts } from "./shortcuts";
import { Stated } from "./Unknown";

interface Props {
  homes: Home[];
  /** The home that gets the focus first, such as the one the user comes back from. */
  startAt: number | null;
  onOpen: (id: number) => void;
}

/** The list of homes. One row is in the tab order, and the arrow keys move to the others. */
export function HomeTable({ homes, startAt, onOpen }: Props) {
  const [current, setCurrent] = useState(startAt);
  const body = useRef<HTMLTableSectionElement>(null);
  const position = Math.max(
    0,
    homes.findIndex((home) => home.id === current),
  );

  const focusRow = (index: number) => {
    const row = body.current?.rows[Math.max(0, Math.min(homes.length - 1, index))];
    row?.focus();
    row?.scrollIntoView({ block: "nearest" });
  };
  const isInside = () => body.current?.contains(document.activeElement) ?? false;
  const step = (by: number) => {
    focusRow(isInside() ? position + by : position);
  };
  useShortcuts({
    g: () => {
      focusRow(position);
    },
    j: () => {
      step(1);
    },
    k: () => {
      step(-1);
    },
  });

  const onKeyDown = (event: KeyboardEvent, home: Home) => {
    if (event.key === "ArrowDown") step(1);
    else if (event.key === "ArrowUp") step(-1);
    else if (event.key === "Enter") onOpen(home.id);
    else return;
    event.preventDefault();
  };

  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            <th>Home</th>
            <th>Type</th>
            <th className="number">Price</th>
            <th className="number">Area</th>
            <th className="number">Rooms</th>
          </tr>
        </thead>
        <tbody ref={body}>
          {homes.map((home, index) => (
            <tr
              key={home.id}
              tabIndex={index === position ? 0 : -1}
              // The row that the user comes back to keeps its place.
              ref={(row) => {
                if (home.id === startAt && !isInside()) row?.focus();
              }}
              onFocus={() => {
                setCurrent(home.id);
              }}
              onClick={() => {
                onOpen(home.id);
              }}
              onKeyDown={(event) => {
                onKeyDown(event, home);
              }}
            >
              <td>
                <b>{home.street}</b>
                <small>
                  {home.postcode} {home.city}
                </small>
              </td>
              <td>{HOME_TYPE_NAMES[home.home_type]}</td>
              <td className="number">
                <b>
                  <Stated value={home.price} as={formatKroner} />
                </b>
              </td>
              <td className="number">
                <Stated value={home.living_area} as={formatArea} />
              </td>
              <td className="number">
                <Stated value={home.rooms} as={formatNumber} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
