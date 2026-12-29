import type { House } from "./api";
import { formatDate, sourceName } from "./format";

/** What the official address register says about the home, and where its position comes from. */
export function AddressSection({ house: { address } }: { house: House }) {
  const { state, looked_up, municipality, is_whole_building, register_name, credit, position } = address;
  const read = looked_up && `${register_name}, read ${formatDate(looked_up)}`;
  return (
    <section>
      <h2>Address</h2>
      {state === "found" && (
        <p>
          Found in the address register{municipality && `, in ${municipality} municipality`}.{" "}
          <small>
            {read}. {credit}
          </small>
        </p>
      )}
      {is_whole_building && (
        <p>We know the building, but not which home in it. A listing can leave out the floor or the door.</p>
      )}
      {state === "not_found" && (
        <p>
          Not found in the address register. The listing can write the address in another way.{" "}
          <small>{read}</small>
        </p>
      )}
      {state === "not_looked_up" && <p>Not looked up in the address register yet.</p>}
      {position?.source && <p>We use the position that {sourceName(position.source)} states.</p>}
      {!position && <p>We do not know where the home is on a map.</p>}
    </section>
  );
}
