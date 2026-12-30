import type { Checked, House, NatureType, NoiseLevel, OpenWater, Surroundings } from "./api";
import { formatNumber } from "./format";
import { noiseStep } from "./noise";
import { upperFirst } from "./unknown";

/** `checked` never means "no risk". It means that a register gave an answer without a warning. */
export type RiskState = "warning" | "checked" | "unknown";

export interface Risk {
  key: "water" | "soil" | "noise" | "plans" | "open_water" | "nature" | "heritage";
  name: string;
  state: RiskState;
  /** The answer in a few words. */
  short: string;
}

export const STATE_NAMES: Record<RiskState, string> = {
  warning: "Warning",
  checked: "Checked",
  unknown: "Not known",
};

/** The red flags that each register can give. The server decides when it gives one. */
const FLAGS: Record<Risk["key"], string[]> = {
  water: ["flood", "erosion", "hollow"],
  soil: ["soil"],
  noise: ["noise"],
  plans: [],
  open_water: [],
  nature: [],
  heritage: [],
};

type Found<Key extends Risk["key"]> = NonNullable<NonNullable<Surroundings[Key]>["found"]>;

/** What each register says about the place of a home. */
export function risksOf(house: House): Risk[] {
  const { surroundings, red_flags: flags } = house;
  const { water, soil, noise, plans, open_water: openWater, nature, heritage } = surroundings;
  const risk = <T>(key: Risk["key"], name: string, answer: Checked<T> | null, tell: (found: T) => string) => {
    if (!answer) return { key, name, state: "unknown", short: "Not checked yet" } as const;
    if (!answer.found) {
      return { key, name, state: "unknown", short: "The register does not have this home" } as const;
    }
    const isWarned = flags.some((flag) => FLAGS[key].includes(flag.key));
    return { key, name, state: isWarned ? "warning" : "checked", short: tell(answer.found) } as const;
  };
  return [
    risk("water", "Flooding", water, tellWater),
    risk("soil", "Contaminated soil", soil, tellSoil),
    risk("noise", "Noise", noise, tellNoise),
    risk("plans", "Local plans", plans, tellPlans),
    { ...risk("open_water", "Lakes and streams", openWater, tellOpenWater), ...tellNotOnMap(house) },
    risk("nature", "Protected nature", nature, tellNature),
    risk("heritage", "Protection of the building", heritage, tellHeritage),
  ];
}

function tellWater({ hollow, threats, municipality_has_marks: hasMarks }: Found<"water">): string {
  const words = [
    threats.length > 0 && "marked by the municipality",
    hollow && "in or beside a hollow",
    threats.length === 0 && !hasMarks && "no marks in this municipality, which tells nothing",
  ].filter((one) => typeof one === "string");
  return words.length > 0 ? upperFirst(words.join(", ")) : "Not marked, and not in a hollow";
}

const tellSoil = ({ cases }: Found<"soil">) =>
  cases.some((one) => one.on_plot) ? "Registered on this land" : "Not registered, which does not mean clean";

function tellNoise({ road, all_roads_mapped: hasAllRoads, rail, airport }: Found<"noise">): string {
  const words = [
    tellLevel("roads", road) ?? (hasAllRoads ? null : "roads not known"),
    tellLevel("railways", rail),
    tellLevel("the airport", airport),
  ].filter((one) => one !== null);
  return words.length > 0 ? upperFirst(words.join("; ")) : "Below 55 dB";
}

function tellLevel(from: string, { day, night, nearby }: NoiseLevel): string | null {
  if (day !== null) return `${from} ${noiseStep(day)}`;
  if (night !== null) return `${from} ${noiseStep(night)} at night`;
  return nearby === null ? null : `${from} ${noiseStep(nearby)} close by`;
}

function tellPlans({ adopted, proposed, nearby }: Found<"plans">): string {
  const words = [
    adopted.length === 0 ? "none for this place" : `${formatNumber(adopted.length)} for this place`,
    proposed.length + nearby.length > 0 && `${formatNumber(proposed.length + nearby.length)} proposed`,
  ].filter((one) => typeof one === "string");
  return upperFirst(words.join(", "));
}

export const WATER_NAMES: Record<OpenWater["type"], string> = {
  lake: "lake or pond (sø)",
  stream: "stream (vandløb)",
};

/** The water on the plot that the map lacks, but that a text, a photo or the user names. */
export function waterNotOnMap({ values, surroundings }: House): OpenWater["type"][] {
  const mapped = surroundings.open_water?.found?.waters.filter(({ distance }) => distance === 0) ?? [];
  return (["lake", "stream"] as const).filter(
    (type) => values[`${type}_on_plot`] === true && !mapped.some((one) => one.type === type),
  );
}

function tellNotOnMap(house: House): { short?: string } {
  const names = waterNotOnMap(house).map((type) => WATER_NAMES[type]);
  return names.length > 0 ? { short: upperFirst(`${names.join(", ")} on the plot, not on the map`) } : {};
}

function tellOpenWater({ waters }: Found<"open_water">): string {
  const names = (some: OpenWater[]) => [...new Set(some.map(({ type }) => WATER_NAMES[type]))].join(", ");
  const onPlot = waters.filter(({ distance }) => distance === 0);
  if (onPlot.length > 0) return upperFirst(`${names(onPlot)} on the plot`);
  if (waters.length > 0) return `None on the plot. Within 100 m: ${names(waters)}`;
  return "None on the map within 100 m";
}

export const NATURE_NAMES: Record<NatureType, string> = {
  lake: "lake or pond (sø)",
  bog: "bog (mose)",
  meadow: "meadow (eng)",
  salt_meadow: "salt meadow (strandeng)",
  heath: "heath (hede)",
  grassland: "grassland (overdrev)",
  unknown: "nature of a type that is not stated",
};

function tellNature(nature: Found<"nature">): string {
  const { areas, share, has_stream: hasStream } = nature;
  const kinds = [...new Set(areas.map(({ type }) => NATURE_NAMES[type])), ...(hasStream ? [STREAM] : [])];
  if (kinds.length > 0)
    return upperFirst(`${kinds.join(", ")}${areas.length > 0 ? `; ${share}% of the plot` : ""}`);
  const nearby = natureNearby(nature);
  if (nearby.length > 0) return `None registered on the plot. Within 100 m: ${nearby.join(", ")}`;
  return "None registered, which does not mean none";
}

const STREAM = "stream (vandløb)";

/** The protected nature within 100 m of the plot, without the types that the plot has itself. */
export function natureNearby(nature: Found<"nature">): string[] {
  const onPlot = new Set(nature.areas.map(({ type }) => type));
  return [
    ...nature.types_nearby.filter((type) => !onPlot.has(type)).map((type) => NATURE_NAMES[type]),
    ...(nature.has_stream_nearby && !nature.has_stream ? [STREAM] : []),
  ];
}

const tellHeritage = ({ is_listed: isListed, preservation_value: value }: Found<"heritage">) =>
  `${isListed ? "Listed (fredet)" : "Not listed"}${value === null ? "" : `, preservation value ${value}`}`;
