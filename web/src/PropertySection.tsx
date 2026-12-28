import type { Building, House, Surroundings } from "./api";
import { formatNumber } from "./format";
import { RegisterPart } from "./RegisterPart";

/** What the registers say about the home itself: its buildings, and its land. */
export function PropertySection({ house }: { house: House }) {
  const { can_check, has_building, has_own_property, property, buildings, valuation } = house.surroundings;
  if (!can_check) return null; // "Plans and risks" says why.
  return (
    <section aria-labelledby="property">
      <h2 id="property">Building and land</h2>
      {has_building && (
        <RegisterPart title="Buildings" answer={buildings}>
          {buildings?.found ? (
            <BuildingFacts
              found={buildings.found}
              isShared={["apartment", "cooperative_home"].includes(house.home_type)}
              plot={property?.found?.has_own_land ? sum(property.found.parcels) : 0}
            />
          ) : (
            <p>The register has no dwelling at this address, or it has several.</p>
          )}
        </RegisterPart>
      )}
      {has_own_property ? (
        <>
          <RegisterPart title="Property" answer={property}>
            {property?.found ? <Land property={property.found} /> : <p>The register has no land here.</p>}
          </RegisterPart>
          <RegisterPart title="Public valuation" answer={valuation}>
            {valuation?.found ? (
              <Valuation valuation={valuation.found} />
            ) : (
              <p>The register has no valuation of this home alone.</p>
            )}
          </RegisterPart>
        </>
      ) : (
        <p>The association owns the land. So the home has no property number and no valuation of its own.</p>
      )}
    </section>
  );
}

const sum = (parts: { area: number }[]) => parts.reduce((total, { area }) => total + area, 0);

type Buildings = NonNullable<NonNullable<Surroundings["buildings"]>["found"]>;

const KINDS: Partial<Record<string, string>> = {
  home: "Another home",
  garage: "Garage",
  carport: "Carport",
  outbuilding: "Outbuilding",
  greenhouse: "Greenhouse",
  open_roof: "Open roof",
  garden_room: "Garden room",
};

const area = (value: number) => `${formatNumber(value)} m²`;
const areaOrNone = (value: number) => (value > 0 ? area(value) : "None registered");

function BuildingFacts({
  found: { unit, main, others, ...floors },
  isShared,
  plot,
}: {
  found: Buildings;
  isShared: boolean;
  /** The size of the home's own land. 0 when we do not know it. */
  plot: number;
}) {
  const dwelling: [string, string | number | null][] = [
    ["Living area", unit.living_area && area(unit.living_area)],
    ["Rooms", unit.rooms],
    ["Bathrooms", unit.bathrooms],
    ["Toilets", unit.toilets],
  ];
  const building: [string, string | number | null][] = [
    ["Built", main.build_year],
    ["Rebuilt or extended", main.rebuilt_year],
    ["Floors, without basement and attic", main.floors],
    ["Basement", areaOrNone(floors.basement)],
    ["Basement approved to live in", floors.basement > 0 ? areaOrNone(floors.basement_to_live_in) : null],
    ["Used attic", areaOrNone(floors.used_attic)],
    ["Outer walls", main.walls],
    ["Roof", main.roof],
    ["Heating", main.heating],
    ["Extra heating", main.extra_heating],
    ["Garage in the building", main.garage && area(main.garage)],
    ["Carport in the building", main.carport && area(main.carport)],
  ];
  const builtOn = [main, ...others].reduce((total, { footprint }) => total + (footprint ?? 0), 0);
  return (
    <>
      <p>The owner reports these facts, so they can be old or wrong.</p>
      <Facts name={isShared ? "The home" : null} facts={dwelling} />
      <Facts name={isShared ? "The whole building" : null} facts={building} />
      {others.length > 0 && <p>Other buildings: {others.map(describe).join("; ")}.</p>}
      {plot > 0 && builtOn > 0 && (
        <p>
          Buildings cover {area(builtOn)} of the {area(plot)}, or {Math.round((builtOn / plot) * 100)}%. The
          local plan decides whether there may be more.
        </p>
      )}
    </>
  );
}

function describe({ kind, footprint, area: size, build_year }: Building): string {
  const known = footprint ?? size;
  return [KINDS[kind] ?? "Another building", known && area(known), build_year && `from ${build_year}`]
    .filter(Boolean)
    .join(", ");
}

/** A small table. A fact that the register does not state is left out. */
function Facts({ name, facts }: { name: string | null; facts: [string, string | number | null][] }) {
  return (
    <table className="lines">
      {name && <caption>{name}</caption>}
      <tbody>
        {facts
          .filter(([, value]) => value !== null)
          .map(([label, value]) => (
            <tr key={label}>
              <th scope="row">{label}</th>
              <td>{value}</td>
            </tr>
          ))}
      </tbody>
    </table>
  );
}

type ValuationFound = NonNullable<NonNullable<Surroundings["valuation"]>["found"]>;

function Valuation({ valuation }: { valuation: ValuationFound }) {
  const { year, property_value, land_value, is_from_old_system, is_indexed } = valuation;
  return (
    <>
      <p>
        {`${formatNumber(property_value)} kr. in ${year}, of which the land is ${formatNumber(land_value)} kr.`}
      </p>
      {is_indexed && <p>It is an older valuation, moved to the prices of {year}.</p>}
      {is_from_old_system && (
        <p>
          It is from the system before the reform, so no tax comes from it. A new valuation is on its way.
        </p>
      )}
      <p>
        A preliminary valuation is not in this register. The{" "}
        <a href="https://www.vurderingsportalen.dk" target="_blank" rel="noreferrer">
          portal of the authorities
        </a>{" "}
        has it.
      </p>
    </>
  );
}

type Property = NonNullable<NonNullable<Surroundings["property"]>["found"]>;

function Land({ property: { number, land_number, has_own_land, parcels } }: { property: Property }) {
  const list = parcels
    .map((parcel) => `${parcel.number} ${parcel.district}, ${area(parcel.area)}`)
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
