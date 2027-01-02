import type { ReactNode } from "react";

import type { House, LocalPlan, NoiseLevel, OpenWater, PlanRules, SoilCase, Surroundings } from "./api";
import { formatDate, formatNumber } from "./format";
import { PlanDocuments } from "./LocalPlans";
import { MoreLine } from "./MoreLine";
import { tellerOf } from "./OtherValues";
import { RedFlagList } from "./RedFlags";
import {
  natureNearby,
  natureNames,
  risksOf,
  stateNames,
  waterNames,
  waterNotOnMap,
  type Risk,
} from "./risks";
import { noiseStep } from "./noise";
import { texts } from "./texts";
import { isShared, lowerFirst, notFoundInRegister, upperFirst } from "./unknown";

/** The warnings, and what the registers say about the place of a home. Each line opens to show the details. */
export function SurroundingsSection({ house }: { house: House }) {
  const { surroundings, red_flags: flags } = house;
  const { plans, open_water: openWater, nature, heritage, water, soil, noise } = surroundings;
  const details: Record<Risk["key"], ReactNode> = {
    water: water?.found && <Water water={water.found} />,
    soil: soil?.found && <Soil soil={soil.found} />,
    noise: noise?.found && <Noise noise={noise.found} />,
    plans: plans?.found && (
      <>
        <Plans plans={plans.found} />
        {plans.found.adopted.some(({ url }) => url) && (
          <PlanDocuments plans={plans.found.adopted} documents={house.documents} />
        )}
        {plans.found.adopted.some(({ rules }) => rules) && <BuiltNow house={house} />}
      </>
    ),
    open_water: (openWater?.found || waterNotOnMap(house).length > 0) && (
      <>
        <WaterNotOnMap house={house} />
        {openWater?.found && <OpenWaterList waters={openWater.found.waters} />}
      </>
    ),
    nature: nature?.found && <Nature nature={nature.found} isShared={isShared(house)} />,
    heritage: heritage?.found && <p>{describeHeritage(heritage.found)}</p>,
  };
  const answers = [water, soil, noise, plans, openWater, nature, heritage].filter(
    (answer) => answer !== null,
  );
  return (
    <>
      <RedFlagList flags={flags} />
      {!surroundings.can_check && <p>{notFoundInRegister()}</p>}
      <div className="risks">
        {risksOf(house).map(({ key, name, state, short }) => (
          <MoreLine
            key={key}
            name={
              <>
                <i className={`sign ${state}`} role="img" aria-label={stateNames()[state]} /> {name}
              </>
            }
            value={<span className={state === "unknown" ? "unknown" : undefined}>{short}</span>}
          >
            {details[key] && (
              <>
                {details[key]}
                {surroundings[key] && (
                  <small>{texts().home.registerPart.read(formatDate(surroundings[key].looked_up))}.</small>
                )}
              </>
            )}
          </MoreLine>
        ))}
      </div>
      {answers.length > 0 && <small>{[...new Set(answers.map(({ credit }) => credit))].join(". ")}</small>}
    </>
  );
}

type WaterFound = NonNullable<NonNullable<Surroundings["water"]>["found"]>;

function Water({ water: { hollow, threats, municipality_has_marks } }: { water: WaterFound }) {
  const words = texts().home.risks.water;
  return (
    <>
      <p>{describeThreats(threats, municipality_has_marks)}</p>
      <p>
        {hollow
          ? words.inHollow(String(Math.round(hollow.depth * 100)), formatNumber(hollow.rain))
          : words.notInHollow}{" "}
        {words.map}
      </p>
    </>
  );
}

function describeThreats(threats: WaterFound["threats"], hasMarks: boolean): string {
  const words = texts().home.risks;
  if (threats.length > 0) {
    return words.water.municipalityMarked(threats.map((one) => words.threats[one]).join(" and "));
  }
  return hasMarks ? words.water.placeNotMarked : words.water.nothingMarked;
}

type SoilFound = NonNullable<NonNullable<Surroundings["soil"]>["found"]>;

function Soil({ soil: { cases, near, in_classified_area, report_url } }: { soil: SoilFound }) {
  const words = texts().home.risks.soil;
  const onPlot = cases.filter((one) => one.on_plot);
  const nearby = cases.filter((one) => !one.on_plot);
  return (
    <>
      <p>
        {onPlot.length > 0 ? words.onLand : words.notRegistered}
        {report_url && (
          <>
            {" "}
            <a href={report_url} target="_blank" rel="noreferrer">
              {words.report}
            </a>
          </>
        )}
      </p>
      <SoilCases cases={onPlot} />
      <p>{nearby.length > 0 ? words.nearRegistered(near) : words.nearNothing(near)}</p>
      <SoilCases cases={nearby} />
      {in_classified_area && <p>{words.classified}</p>}
    </>
  );
}

function SoilCases({ cases }: { cases: SoilCase[] }) {
  if (cases.length === 0) return null;
  const words = texts().home.risks.soil;
  return (
    <ul className="plans">
      {cases.map(({ number, name, statuses, nuance, distance, on_plot }) => (
        <li key={number}>
          {name || words.caseWithoutName}
          <small>
            {" "}
            {[
              words.caseOf(statuses.map((one) => words.statuses[one]).join(" and "), number),
              nuance && words.nuances[nuance],
              !on_plot && words.away(formatNumber(distance)),
            ]
              .filter(Boolean)
              .join(", ")}
          </small>
        </li>
      ))}
    </ul>
  );
}

function WaterNotOnMap({ house }: { house: House }) {
  const words = texts().home.risks;
  return waterNotOnMap(house).map((type) => {
    const [teller] = house.stated[`${type}_on_plot`] ?? [];
    if (!teller) return null;
    return (
      <p key={type}>
        {words.onPlot.source(upperFirst(waterNames()[type]), lowerFirst(tellerOf(teller)))}
        {teller.source !== null && words.onPlot.modelRead}
      </p>
    );
  });
}

function OpenWaterList({ waters }: { waters: OpenWater[] }) {
  const words = texts().home.risks.openWater;
  const isUnprotected = waters.some((one) => one.distance === 0 && !one.is_protected);
  return (
    <>
      {waters.length > 0 && (
        <ul className="plans">
          {waters.map((water, at) => (
            <li key={at}>
              {upperFirst(waterNames()[water.type])}, {placeOf(water)}
              {water.is_protected ? words.protected : words.notProtected}
            </li>
          ))}
        </ul>
      )}
      {isUnprotected && <p>{words.stillProtected}</p>}
      <p>{words.pondMissing}</p>
    </>
  );
}

function placeOf({ type, distance, on_plot: size }: OpenWater): string {
  const words = texts().home.risks.openWater;
  if (distance > 0) return words.from(distance);
  return type === "lake" ? words.lakeOnPlot(formatNumber(size)) : words.atEdge;
}

type NatureFound = NonNullable<NonNullable<Surroundings["nature"]>["found"]>;

function Nature({ nature, isShared }: { nature: NatureFound; isShared: boolean }) {
  const words = texts().home.risks;
  const { areas, has_stream: hasStream } = nature;
  const hasNature = areas.length > 0 || hasStream;
  const nearby = natureNearby(nature);
  return (
    <>
      {isShared && <p>{words.nature.sharedLand}</p>}
      {hasNature && (
        <ul className="plans">
          {areas.map(({ type, on_plot: size }, at) => (
            <li key={at}>{words.nature.areaOnPlot(upperFirst(natureNames()[type]), formatNumber(size))}</li>
          ))}
          {hasStream && <li>{words.streamOnPlot}</li>}
        </ul>
      )}
      {hasNature && <p>{words.nature.law}</p>}
      {nearby.length > 0 && <p>{words.nature.near(nearby.join(", "))}</p>}
      <p>{words.nature.guide}</p>
    </>
  );
}

type NoiseFound = NonNullable<NonNullable<Surroundings["noise"]>["found"]>;

function Noise({ noise: { road, all_roads_mapped, rail, airport } }: { noise: NoiseFound }) {
  const words = texts().home.risks.noise;
  const quietRoad = all_roads_mapped ? words.below(55) : words.quietRoads;
  return (
    <>
      <ul className="plans">
        <li>{`${words.roads} ${describeNoise(road, quietRoad)}`}</li>
        <li>
          {`${words.railways} ${describeNoise(
            rail,
            rail.nearby === null ? words.nothingFromRailways : words.below(55),
          )}`}
        </li>
        <li>{`${words.airport} ${describeNoise(airport, words.below(55))}`}</li>
      </ul>
      <p>{words.about}</p>
    </>
  );
}

function describeNoise({ day, night, nearby }: NoiseLevel, quiet: string): string {
  const words = texts().home.risks.noise;
  const atHome =
    day === null && night === null
      ? quiet
      : words.atHome(
          day === null ? words.below(55) : noiseStep(day),
          night === null ? words.below(50) : noiseStep(night),
        );
  return nearby !== null && nearby > (day ?? 0) ? `${atHome}${words.loudest(noiseStep(nearby))}` : atHome;
}

type PlansFound = NonNullable<NonNullable<Surroundings["plans"]>["found"]>;

function Plans({ plans: { adopted, proposed, nearby, near } }: { plans: PlansFound }) {
  const words = texts().home.risks.plans;
  return (
    <>
      {adopted.length === 0 && <p>{words.none}</p>}
      <PlanList plans={adopted} />
      {proposed.length > 0 && <p>{words.proposed}</p>}
      <PlanList plans={proposed} />
      <p>{nearby.length > 0 ? words.proposedNear(near) : words.noProposalNear(near)}</p>
      <PlanList plans={nearby} />
    </>
  );
}

function PlanList({ plans }: { plans: LocalPlan[] }) {
  if (plans.length === 0) return null;
  return (
    <ul className="plans">
      {plans.map((plan) => {
        const name = plan.number === plan.name ? plan.name : `${plan.number} ${plan.name}`;
        return (
          <li key={`${plan.number} ${plan.name}`}>
            {plan.url ? (
              <a href={plan.url} target="_blank" rel="noreferrer">
                {name}
              </a>
            ) : (
              name
            )}
            <small> {describePlan(plan)}</small>
            {plan.rules && <Rules rules={plan.rules} />}
          </li>
        );
      })}
    </ul>
  );
}

/** The numbers of a plan. The document has more rules, and the municipality decides. */
function Rules({ rules }: { rules: PlanRules }) {
  const words = texts().home.risks.plans.rules;
  const { share, floors, height, zone, part } = rules;
  const lines: [string, string | null][] = [
    [words.share, share === null ? null : `${formatNumber(share)}%`],
    [words.floors, floors === null ? null : formatNumber(floors)],
    [words.height, height === null ? null : `${formatNumber(height)} m`],
    [words.zone, zone === null ? null : (words.zones[zone as "Byzone"] ?? zone)],
  ];
  return (
    <>
      <table className="lines">
        {part !== null && <caption>{words.part(part)}</caption>}
        <tbody>
          {lines.map(([label, value]) => (
            <tr key={label}>
              <th scope="row">{label}</th>
              <td>{value ?? <span className="unknown">{words.notStated}</span>}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {rules.is_part_unknown && <p>{words.partUnknown}</p>}
      {rules.differs_by_use && <p>{words.differsByUse}</p>}
    </>
  );
}

/** How much floor area the home has now, to compare with the share of a plan. */
function BuiltNow({ house }: { house: House }) {
  const { property, buildings } = house.surroundings;
  const land = property?.found?.has_own_land
    ? property.found.parcels.reduce((total, { area }) => total + area, 0)
    : 0;
  const { main, unit } = buildings?.found ?? {};
  const floors = main?.area ?? 0;
  // The floors of a building with several homes do not belong to this land alone.
  const shared = main?.living_area !== unit?.living_area;
  const words = texts().home.risks.plans.rules;
  return (
    <p>
      {!shared && land > 0 && floors > 0 && (
        <>{words.builtNow(formatNumber(floors), formatNumber(land), Math.round((floors / land) * 100))} </>
      )}
      {words.rest}
    </p>
  );
}

function describePlan({ use, since, until }: LocalPlan): string {
  const words = texts().home.risks.plans;
  const hearing = until && words.hearing(formatDate(until));
  return [use, hearing ?? (since && words.from(formatDate(since)))].filter(Boolean).join(", ");
}

function describeHeritage(found: { is_listed: boolean; preservation_value: number | null }): string {
  const words = texts().home.risks.heritage;
  const value = found.preservation_value === null ? words.none : words.value(found.preservation_value);
  return words.sentence(found.is_listed, value);
}
