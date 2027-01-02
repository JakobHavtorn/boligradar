import type { Building, Field, Group, House, Surroundings } from "./api";
import { FieldValue } from "./FieldValue";
import { formatDate, formatNumber, formatValue } from "./format";
import { Help } from "./Help";
import { KEY_FACTS } from "./KeyFacts";
import { Origin } from "./Origin";
import { OtherValues } from "./OtherValues";
import { ParkingSection } from "./ParkingSection";
import { RegisterDiffers } from "./RegisterDiffers";
import { texts, write } from "./texts";
import { isFactOfHome, isShared, notFoundInRegister, unknownByReason, upperFirst } from "./unknown";

interface Props {
  house: House;
  fields: Map<string, Field>;
}

/** The facts of the home itself. The listing, its text, its photos and the building register meet in one place. */
export function HomeFacts({ house, fields }: Props) {
  const words = texts().home.theHome;
  const isKnown = ({ key }: Field) => (house.values[key] ?? null) !== null;
  const own = [...fields.values()].filter(isFactOfHome);
  const applies = ({ key }: Field) => !house.not_applicable.includes(key);
  const applying = own.filter((field) => applies(field) && !KEY_FACTS.includes(field.key));
  const unknown = applying.filter((field) => !isKnown(field)).map(({ key }) => key);
  // A plot has no building at all, and the costs say so. A long list of missing rooms would add nothing.
  const others = house.home_type === "plot" ? [] : own.filter((field) => !applies(field));
  const worthNaming = others.filter((field) => !field.is_of_one_type);
  return (
    <>
      <div className="columns">
        {[words.tables.space, words.tables.condition].map((name, at) => {
          const group: Group = at === 0 ? "home" : "condition";
          const known = applying.filter((field) => field.group === group && isKnown(field));
          const registered = registerFacts(house).filter((fact) => fact.group === group);
          if (known.length + registered.length === 0) return null;
          return (
            <table className="lines" key={group}>
              <caption>{name}</caption>
              <tbody>
                {known.map((field) => (
                  <tr key={field.key}>
                    <th scope="row">
                      {write(field.label)}
                      <Origin field={field} house={house} />
                    </th>
                    <td>
                      <FieldValue field={field} home={house} isInWords />
                      <OtherValues field={field} house={house} />
                      <RegisterDiffers field={field} house={house} />
                      <NotFitting field={field} house={house} fields={fields} />
                    </td>
                  </tr>
                ))}
                {registered.map(({ label, value }) => (
                  <tr key={label}>
                    <th scope="row">
                      {label}
                      <Help of={label}>{words.bbr}</Help>
                    </th>
                    <td>{value}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          );
        })}
      </div>
      <ParkingSection house={house} />
      {[...unknownByReason(unknown, house, fields)].map(([reason, labels]) => (
        <p key={reason}>
          <span className="unknown">{upperFirst(reason)}:</span> {labels.join(", ")}.
        </p>
      ))}
      {worthNaming.length > 0 && (
        <p>
          <small>{words.doesNotApply(worthNaming.map(({ label }) => write(label)).join("; "))}</small>
        </p>
      )}
      <BuildingRegister house={house} />
    </>
  );
}

/** What the building register adds in words, or why it adds nothing. */
function BuildingRegister({ house }: { house: House }) {
  const { can_check, has_building, buildings, property } = house.surroundings;
  const words = texts().home.theHome;
  if (!has_building) return null;
  if (!can_check) return <p>{`${words.buildingRegister.title}: ${notFoundInRegister()}`}</p>;
  if (!buildings) return <p>{words.buildingRegister.notCheckedYet}</p>;
  const { found, looked_up, credit } = buildings;
  const plot = property?.found?.has_own_land
    ? property.found.parcels.reduce((total, { area }) => total + area, 0)
    : 0;
  const builtOn = found
    ? [found.main, ...found.others].reduce((total, { footprint }) => total + (footprint ?? 0), 0)
    : 0;
  return (
    <>
      {!found && <p>{words.buildingRegister.noDwelling}</p>}
      {found && found.others.length > 0 && (
        <p>{words.buildingRegister.others(found.others.map(describe).join("; "))}</p>
      )}
      {plot > 0 && builtOn > 0 && (
        <p>
          {words.buildingRegister.cover(inArea(builtOn), inArea(plot), Math.round((builtOn / plot) * 100))}
        </p>
      )}
      <small>
        {words.buildingRegister.title}, {texts().home.registers.read(formatDate(looked_up))}. {credit}
      </small>
    </>
  );
}

const inArea = (value: number) => `${formatNumber(value)} m²`;
const areaOrNone = (value: number) => (value > 0 ? inArea(value) : texts().home.theHome.noneRegistered);

interface RegisterFact {
  group: Group;
  label: string;
  value: string;
}

/** The facts that only the building register has. A fact that it does not state is left out. */
function registerFacts(house: House): RegisterFact[] {
  const found: Buildings | null | undefined = house.surroundings.buildings?.found;
  if (!found) return [];
  const { main, basement, basement_to_live_in: toLiveIn, used_attic: attic } = found;
  const of = isShared(house) ? texts().home.theHome.registerFacts.ofBuilding : "";
  const words = texts().home.theHome.registerFacts;
  const facts: [Group, string, string | null][] = [
    ["home", words.basement(of), basement > 0 ? areaOrNone(toLiveIn) : null],
    ["home", words.attic(of), areaOrNone(attic)],
    ["condition", words.walls, main.walls],
    ["condition", words.extraHeating, main.extra_heating],
  ];
  return facts.flatMap(([group, label, value]) => (value === null ? [] : [{ group, label, value }]));
}

type Buildings = NonNullable<NonNullable<Surroundings["buildings"]>["found"]>;

function describe({ kind, footprint, area, build_year }: Building): string {
  const words = texts().home.theHome;
  const known = footprint ?? area;
  return [
    words.kinds[kind] ?? words.kinds.other,
    known && inArea(known),
    build_year != null && texts().home.parts.builtIn(String(build_year)),
  ]
    .filter(Boolean)
    .join(", ");
}

/** A state that a photo shows, beside the year of renewal that a text gives and that does not fit it. */
function NotFitting({ field, house, fields }: { field: Field; house: House; fields: Map<string, Field> }) {
  const year = fields.get(house.not_fitting[field.key] ?? "");
  const renewed = year && house.values[year.key];
  if (!year || renewed === null || renewed === undefined) return null;
  return (
    <small className="other-value">
      {texts().home.theHome.notFitting(write(year.label), formatValue(year, renewed))}
    </small>
  );
}
