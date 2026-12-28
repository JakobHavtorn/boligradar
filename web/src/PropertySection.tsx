import type { House, Surroundings } from "./api";
import { formatNumber } from "./format";
import { RegisterPart } from "./RegisterPart";

/** What the registers say about the home itself: its property and its land. */
export function PropertySection({ house: { surroundings } }: { house: House }) {
  const { can_check, property } = surroundings;
  if (!can_check) return null; // "Plans and risks" says why.
  return (
    <section aria-labelledby="property">
      <h2 id="property">Building and land</h2>
      <RegisterPart title="Property" answer={property}>
        {property?.found ? <Land property={property.found} /> : <p>The register has no land here.</p>}
      </RegisterPart>
    </section>
  );
}

type Property = NonNullable<NonNullable<Surroundings["property"]>["found"]>;

function Land({ property: { number, land_number, has_own_land, parcels } }: { property: Property }) {
  const list = parcels
    .map(({ number, district, area }) => `${number} ${district}, ${formatNumber(Number(area))} m²`)
    .join("; ");
  return (
    <>
      <p>
        {number === null
          ? "Several dwellings share this address, so we cannot tell the number of the property."
          : `Property number (BFE) ${number}.`}
        {!has_own_land && ` The land belongs to property ${land_number}, and not to this home alone.`}
      </p>
      <p>{list ? `Land (matrikel): ${list}.` : "The register has no valid parcel here."}</p>
    </>
  );
}
