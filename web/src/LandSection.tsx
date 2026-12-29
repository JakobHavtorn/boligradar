import type { House, Surroundings } from "./api";
import { formatNumber } from "./format";
import { RegisterPart } from "./RegisterPart";

/** The property number and the land of a home. An association owns the land of its homes. */
export function LandSection({ house: { surroundings } }: { house: House }) {
  const { can_check: canCheck, has_own_property: hasOwnProperty, property } = surroundings;
  if (!hasOwnProperty) return null; // The public valuation says why.
  return (
    <section>
      <RegisterPart title="Property and land" answer={property} canCheck={canCheck}>
        {property?.found ? <Land property={property.found} /> : <p>The register has no land here.</p>}
      </RegisterPart>
    </section>
  );
}

type Property = NonNullable<NonNullable<Surroundings["property"]>["found"]>;

function Land({ property: { number, land_number, has_own_land, parcels } }: { property: Property }) {
  const list = parcels
    .map((parcel) => `${parcel.number} ${parcel.district}, ${formatNumber(parcel.area)} m²`)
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
