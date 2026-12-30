import type { ReactNode } from "react";

import type { House, LocalPlan, NoiseLevel, OpenWater, PlanRules, SoilCase, Surroundings } from "./api";
import { formatDate, formatNumber } from "./format";
import { PlanDocuments } from "./LocalPlans";
import { MoreLine } from "./MoreLine";
import { tellerOf } from "./OtherValues";
import { RedFlagList } from "./RedFlags";
import {
  NATURE_NAMES,
  natureNearby,
  WATER_NAMES,
  risksOf,
  STATE_NAMES,
  waterNotOnMap,
  type Risk,
} from "./risks";
import { noiseStep } from "./noise";
import { NOT_FOUND_IN_REGISTER, upperFirst } from "./unknown";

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
    nature: nature?.found && (
      <Nature
        nature={nature.found}
        isShared={house.home_type === "apartment" || house.home_type === "cooperative_home"}
      />
    ),
    heritage: heritage?.found && <p>{describeHeritage(heritage.found)}</p>,
  };
  const answers = [water, soil, noise, plans, openWater, nature, heritage].filter(
    (answer) => answer !== null,
  );
  return (
    <>
      <RedFlagList flags={flags} />
      {!surroundings.can_check && <p>{NOT_FOUND_IN_REGISTER}</p>}
      <div className="risks">
        {risksOf(house).map(({ key, name, state, short }) => (
          <MoreLine
            key={key}
            name={
              <>
                <i className={`sign ${state}`} role="img" aria-label={STATE_NAMES[state]} /> {name}
              </>
            }
            value={<span className={state === "unknown" ? "unknown" : undefined}>{short}</span>}
          >
            {details[key] && (
              <>
                {details[key]}
                {surroundings[key] && <small>Read {formatDate(surroundings[key].looked_up)}.</small>}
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

const THREATS = { flood: "can be flooded", erosion: "can lose land to the sea" };

function Water({ water: { hollow, threats, municipality_has_marks } }: { water: WaterFound }) {
  return (
    <>
      <p>{describeThreats(threats, municipality_has_marks)}</p>
      <p>
        {hollow
          ? `In or beside a hollow, up to ${formatNumber(Math.round(hollow.depth * 100))} cm deep. ${formatNumber(hollow.rain)} mm of rain fills it.`
          : "Not in a hollow where rain collects."}{" "}
        The map of hollows does not know about drains and protection.
      </p>
    </>
  );
}

function describeThreats(threats: WaterFound["threats"], hasMarks: boolean): string {
  if (threats.length > 0) {
    return `The municipality has marked this place, because it ${threats.map((one) => THREATS[one]).join(" and ")}.`;
  }
  return hasMarks
    ? "The municipality has not marked this place for flooding or erosion."
    : "The municipality has not marked any place for flooding or erosion, so this tells nothing about the home.";
}

type SoilFound = NonNullable<NonNullable<Surroundings["soil"]>["found"]>;

const SOIL_STATUSES = { suspected: "suspected (V1)", documented: "documented (V2)" };
const SOIL_NUANCES = {
  f0: "F0: harmless for the use of house and garden",
  f1: "F1: harmless when you follow simple advice",
  f2: "F2: can harm, or needs a closer look",
};

function Soil({ soil: { cases, near, in_classified_area, report_url } }: { soil: SoilFound }) {
  const onPlot = cases.filter((one) => one.on_plot);
  const nearby = cases.filter((one) => !one.on_plot);
  return (
    <>
      <p>
        {onPlot.length > 0
          ? "Registered on this land:"
          : "This land is not registered. That does not mean clean, because nobody has looked at most plots."}
        {report_url && (
          <>
            {" "}
            <a href={report_url} target="_blank" rel="noreferrer">
              Report of the authorities
            </a>
          </>
        )}
      </p>
      <SoilCases cases={onPlot} />
      <p>{nearby.length > 0 ? `Registered within ${near} m:` : `Nothing else within ${near} m.`}</p>
      <SoilCases cases={nearby} />
      {in_classified_area && (
        <p>
          The municipality classes this area as lightly contaminated, as in most towns. Soil that you remove
          may need a test.
        </p>
      )}
    </>
  );
}

function SoilCases({ cases }: { cases: SoilCase[] }) {
  if (cases.length === 0) return null;
  return (
    <ul className="plans">
      {cases.map(({ number, name, statuses, nuance, distance, on_plot }) => (
        <li key={number}>
          {name || "Case without a name"}
          <small>
            {" "}
            {[
              `${statuses.map((one) => SOIL_STATUSES[one]).join(" and ")}, case ${number}`,
              nuance && SOIL_NUANCES[nuance],
              !on_plot && `${formatNumber(distance)} m away`,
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
  return waterNotOnMap(house).map((type) => {
    const [teller] = house.stated[`${type}_on_plot`] ?? [];
    if (!teller) return null;
    return (
      <p key={type}>
        {upperFirst(WATER_NAMES[type])} on the plot. Source: {lowerFirst(tellerOf(teller))}.
        {teller.source !== null && " A model read this, so it can be wrong."}
      </p>
    );
  });
}

const lowerFirst = (text: string) => text.charAt(0).toLowerCase() + text.slice(1);

function OpenWaterList({ waters }: { waters: OpenWater[] }) {
  const isUnprotected = waters.some((one) => one.distance === 0 && !one.is_protected);
  return (
    <>
      {waters.length > 0 && (
        <ul className="plans">
          {waters.map((water, at) => (
            <li key={at}>
              {upperFirst(WATER_NAMES[water.type])}, {placeOf(water)},{" "}
              {water.is_protected ? "protected (§ 3)" : "not registered as protected"}
            </li>
          ))}
        </ul>
      )}
      {isUnprotected && (
        <p>
          Water that is not registered can still be protected, such as a lake from 100 m². Ask the
          municipality before you change it.
        </p>
      )}
      <p>A small garden pond is often missing on the map. A stream in a pipe is not shown.</p>
    </>
  );
}

function placeOf({ type, distance, on_plot: size }: OpenWater): string {
  if (distance > 0) return `${distance} m from the plot`;
  return type === "lake" ? `${formatNumber(size)} m² of it on the plot` : "on the plot or at its edge";
}

type NatureFound = NonNullable<NonNullable<Surroundings["nature"]>["found"]>;

function Nature({ nature, isShared }: { nature: NatureFound; isShared: boolean }) {
  const { areas, has_stream: hasStream } = nature;
  const hasNature = areas.length > 0 || hasStream;
  const nearby = natureNearby(nature);
  return (
    <>
      {isShared && <p>The homes of the building share this land.</p>}
      {hasNature && (
        <ul className="plans">
          {areas.map(({ type, on_plot: size }, at) => (
            <li key={at}>
              {upperFirst(NATURE_NAMES[type])}, {formatNumber(size)} m² of it on the plot
            </li>
          ))}
          {hasStream && <li>Stream (vandløb), on the plot or at its edge</li>}
        </ul>
      )}
      {hasNature && (
        <p>
          The law protects this nature (§ 3). To change it, such as to dig, drain or build, you need a permit
          from the municipality.
        </p>
      )}
      {nearby.length > 0 && <p>Near the plot, within 100 m: {nearby.join(", ")}.</p>}
      <p>
        The register is a guide. A small pond, a ditch, or nature that nobody registered can still be there.
      </p>
    </>
  );
}

type NoiseFound = NonNullable<NonNullable<Surroundings["noise"]>["found"]>;

function Noise({ noise: { road, all_roads_mapped, rail, airport } }: { noise: NoiseFound }) {
  const quietRoad = all_roads_mapped
    ? "below 55 dB"
    : "not known, because the map has only large roads here, and none of them reaches the home";
  return (
    <>
      <ul className="plans">
        <li>Roads: {describeNoise(road, quietRoad)}</li>
        <li>
          Railways:{" "}
          {describeNoise(rail, rail.nearby === null ? "nothing from the large railways" : "below 55 dB")}
        </li>
        <li>Copenhagen Airport: {describeNoise(airport, "below 55 dB")}</li>
      </ul>
      <p>
        Calculated for 2022, outside, at most 10 m from the address point of the home. A barrier or a railway
        that lies lower can keep loud noise away from the house. The limits for homes are 58 dB from roads, 64
        dB from railways and 55 dB from airports.
      </p>
    </>
  );
}

function describeNoise({ day, night, nearby }: NoiseLevel, quiet: string): string {
  const atHome =
    day === null && night === null
      ? quiet
      : `${day === null ? "below 55 dB" : noiseStep(day)} over a day, ${night === null ? "below 50 dB" : noiseStep(night)} at night`;
  return nearby !== null && nearby > (day ?? 0)
    ? `${atHome}. The loudest spot within 50 m: ${noiseStep(nearby)}`
    : atHome;
}

type PlansFound = NonNullable<NonNullable<Surroundings["plans"]>["found"]>;

function Plans({ plans: { adopted, proposed, nearby, near } }: { plans: PlansFound }) {
  return (
    <>
      {adopted.length === 0 && <p>No local plan holds for this place.</p>}
      <PlanList plans={adopted} />
      {proposed.length > 0 && <p>Proposed for this place:</p>}
      <PlanList plans={proposed} />
      <p>{nearby.length > 0 ? `Proposed within ${near} m:` : `No other proposal within ${near} m.`}</p>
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

const NOT_STATED = "not stated in the register, see the plan";
const ZONES: Partial<Record<string, string>> = {
  Byzone: "town (byzone)",
  Landzone: "countryside (landzone)",
  Sommerhusområde: "holiday homes (sommerhusområde)",
};

/** The numbers of a plan. The document has more rules, and the municipality decides. */
function Rules({ rules }: { rules: PlanRules }) {
  const { share, floors, height, zone, part } = rules;
  const lines: [string, string | null][] = [
    ["Most floor area, of the land (bebyggelsesprocent)", share === null ? null : `${formatNumber(share)}%`],
    ["Most floors", floors === null ? null : formatNumber(floors)],
    ["Greatest height", height === null ? null : `${formatNumber(height)} m`],
    ["Zone", zone === null ? null : (ZONES[zone] ?? zone)],
  ];
  return (
    <>
      <table className="lines">
        {part !== null && <caption>Part {part} of the plan, where the home is</caption>}
        <tbody>
          {lines.map(([label, value]) => (
            <tr key={label}>
              <th scope="row">{label}</th>
              <td>{value ?? <span className="unknown">{NOT_STATED}</span>}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {rules.is_part_unknown && (
        <p>
          The plan has parts with their own rules, and the register does not tell which part has the home.
          These numbers are of the whole plan.
        </p>
      )}
      {rules.differs_by_use && <p>The plan has other numbers for some uses, such as terraced houses.</p>}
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
  const isShared = main?.living_area !== unit?.living_area;
  return (
    <p>
      {!isShared && land > 0 && floors > 0 && (
        <>
          The home has {formatNumber(floors)} m² of floors now (BBR) on {formatNumber(land)} m² of land
          (Matriklen), or {Math.round((floors / land) * 100)}%. Garages and sheds are not in it, and can count
          in part.{" "}
        </>
      )}
      The plan can also set the share for a whole area, and older rules can hold beside it. The municipality
      decides.
    </p>
  );
}

function describePlan({ use, since, until }: LocalPlan): string {
  const hearing = until && `hearing until ${formatDate(until)}`;
  return [use, hearing ?? (since && `from ${formatDate(since)}`)].filter(Boolean).join(", ");
}

function describeHeritage(found: { is_listed: boolean; preservation_value: number | null }): string {
  const value =
    found.preservation_value === null
      ? "It has no preservation value in the register."
      : `Its preservation value is ${found.preservation_value}, where 1 is the highest and 9 the lowest.`;
  return `The building is ${found.is_listed ? "listed (fredet)" : "not listed (fredet)"}. ${value}`;
}
