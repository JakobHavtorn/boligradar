import type { House, Surroundings } from "./api";
import { formatNumber } from "./format";
import { RegisterPart } from "./RegisterPart";
import { texts } from "./texts";

/** The property number and the land of a home. An association owns the land of its homes. */
export function LandSection({ house: { surroundings } }: { house: House }) {
  const { can_check: canCheck, has_own_property: hasOwnProperty, property } = surroundings;
  if (!hasOwnProperty) return null; // The public valuation says why.
  return (
    <section>
      <RegisterPart title={texts().home.land.title} answer={property} canCheck={canCheck}>
        {property?.found ? <Land property={property.found} /> : <p>{texts().home.land.noLand}</p>}
      </RegisterPart>
    </section>
  );
}

type Property = NonNullable<NonNullable<Surroundings["property"]>["found"]>;

function Land({ property: { number, land_number, has_own_land, parcels } }: { property: Property }) {
  const words = texts().home.land;
  const list = parcels
    .map((parcel) => `${parcel.number} ${parcel.district}, ${formatNumber(parcel.area)} m²`)
    .join("; ");
  return (
    <>
      <p>
        {number === null ? words.shared : words.number(number)}
        {!has_own_land && words.belongsTo(land_number)}
      </p>
      <p>{list ? words.matrikel(list) : words.noParcel}</p>
    </>
  );
}
