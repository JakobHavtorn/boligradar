import type { House } from "./api";
import { formatDate, sourceName } from "./format";
import { texts } from "./texts";

/** What the official address register says about the home, and where its position comes from. */
export function AddressSection({ house: { address } }: { house: House }) {
  const { state, looked_up, municipality, is_whole_building, register_name, credit, position } = address;
  const words = texts().home.address;
  const read = looked_up && `${register_name}, ${texts().home.registers.read(formatDate(looked_up))}`;
  return (
    <section>
      <h3>{words.title}</h3>
      {state === "found" && (
        <p>
          {words.found(municipality)}{" "}
          <small>
            {read}. {credit}
          </small>
        </p>
      )}
      {is_whole_building && <p>{words.wholeBuilding}</p>}
      {state === "not_found" && (
        <p>
          {words.notFound} <small>{read}</small>
        </p>
      )}
      {state === "not_looked_up" && <p>{words.notLookedUp}</p>}
      {position?.source && <p>{words.positionOf(sourceName(position.source))}</p>}
    </section>
  );
}
