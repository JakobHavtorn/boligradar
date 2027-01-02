import type { Checked, House, NatureType, NoiseLevel, OpenWater, Surroundings } from "./api";
import { formatNumber } from "./format";
import { noiseStep } from "./noise";
import { texts } from "./texts";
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

/** The name of each state of a risk, in the language of the page. */
export const stateNames = () => texts().home.risks.states;

/** The name of each kind of open water, in the language of the page. */
export const waterNames = (): Record<OpenWater["type"], string> => texts().home.risks.waterNames;

/** The name of each kind of protected nature, in the language of the page. */
export const natureNames = (): Record<NatureType, string> => texts().home.risks.natureNames;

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
  const words = texts().home.risks;
  const risk = <T>(key: Risk["key"], name: string, answer: Checked<T> | null, tell: (found: T) => string) => {
    if (!answer) return { key, name, state: "unknown", short: words.notCheckedYet } as const;
    if (!answer.found) {
      return { key, name, state: "unknown", short: words.registerHasNoHome } as const;
    }
    const isWarned = flags.some((flag) => FLAGS[key].includes(flag.key));
    return { key, name, state: isWarned ? "warning" : "checked", short: tell(answer.found) } as const;
  };
  return [
    risk("water", words.names.water, water, tellWater),
    risk("soil", words.names.soil, soil, tellSoil),
    risk("noise", words.names.noise, noise, tellNoise),
    risk("plans", words.names.plans, plans, tellPlans),
    {
      ...risk("open_water", words.names.openWater, openWater, tellOpenWater),
      ...tellNotOnMap(house),
    },
    risk("nature", words.names.nature, nature, tellNature),
    risk("heritage", words.names.heritage, heritage, tellHeritage),
  ];
}

function tellWater({ hollow, threats, municipality_has_marks: hasMarks }: Found<"water">): string {
  const words = texts().home.risks.water;
  const list = [
    threats.length > 0 && words.marked,
    hollow && words.hollow,
    threats.length === 0 && !hasMarks && words.noMarks,
  ].filter((one) => typeof one === "string");
  return list.length > 0 ? upperFirst(list.join(", ")) : words.notMarked;
}

const tellSoil = ({ cases }: Found<"soil">) => {
  const words = texts().home.risks.soil;
  return cases.some((one) => one.on_plot) ? words.registered : words.notRegisteredShort;
};

function tellNoise({ road, all_roads_mapped: hasAllRoads, rail, airport }: Found<"noise">): string {
  const words = texts().home.risks.noise;
  const list = [
    tellLevel("roads", road) ?? (hasAllRoads ? null : words.roadsNotKnown),
    tellLevel("railways", rail),
    tellLevel("airport", airport),
  ].filter((one) => one !== null);
  return list.length > 0 ? upperFirst(list.join("; ")) : words.below(55);
}

function tellLevel(
  from: "roads" | "railways" | "airport",
  { day, night, nearby }: NoiseLevel,
): string | null {
  const words = texts().home.risks.noise;
  const name = words.from[from];
  if (day !== null) return `${name} ${noiseStep(day)}`;
  if (night !== null) return `${name} ${words.atNight(noiseStep(night))}`;
  return nearby === null ? null : `${name} ${words.closeBy(noiseStep(nearby))}`;
}

function tellPlans({ adopted, proposed, nearby }: Found<"plans">): string {
  const words = texts().home.risks.plans;
  const list = [
    adopted.length === 0 ? words.noneHere : words.hereCount(formatNumber(adopted.length)),
    proposed.length + nearby.length > 0 && words.proposedCount(formatNumber(proposed.length + nearby.length)),
  ].filter((one) => typeof one === "string");
  return upperFirst(list.join(", "));
}

/** The water on the plot that the map lacks, but that a text, a photo or the user names. */
export function waterNotOnMap({ values, surroundings }: House): OpenWater["type"][] {
  const mapped = surroundings.open_water?.found?.waters.filter(({ distance }) => distance === 0) ?? [];
  return (["lake", "stream"] as const).filter(
    (type) => values[`${type}_on_plot`] === true && !mapped.some((one) => one.type === type),
  );
}

function tellNotOnMap(house: House): { short?: string } {
  const names = waterNotOnMap(house).map((type) => waterNames()[type]);
  return names.length > 0 ? { short: upperFirst(texts().home.risks.onPlot.notOnMap(names.join(", "))) } : {};
}

function tellOpenWater({ waters }: Found<"open_water">): string {
  const words = texts().home.risks.openWater;
  const names = (some: OpenWater[]) => [...new Set(some.map(({ type }) => waterNames()[type]))].join(", ");
  const onPlot = waters.filter(({ distance }) => distance === 0);
  if (onPlot.length > 0) return upperFirst(words.onPlot(names(onPlot)));
  if (waters.length > 0) return words.noneOnPlot(names(waters));
  return words.none;
}

function tellNature(nature: Found<"nature">): string {
  const words = texts().home.risks.nature;
  const { areas, share, has_stream: hasStream } = nature;
  const kinds = [
    ...new Set(areas.map(({ type }) => natureNames()[type])),
    ...(hasStream ? [texts().home.risks.streamName] : []),
  ];
  if (kinds.length > 0)
    return upperFirst(areas.length > 0 ? words.withShare(kinds.join(", "), String(share)) : kinds.join(", "));
  const nearby = natureNearby(nature);
  if (nearby.length > 0) return words.noneOnPlot(nearby.join(", "));
  return words.none;
}

/** The protected nature within 100 m of the plot, without the types that the plot has itself. */
export function natureNearby(nature: Found<"nature">): string[] {
  const onPlot = new Set(nature.areas.map(({ type }) => type));
  return [
    ...nature.types_nearby.filter((type) => !onPlot.has(type)).map((type) => natureNames()[type]),
    ...(nature.has_stream_nearby && !nature.has_stream ? [texts().home.risks.streamName] : []),
  ];
}

const tellHeritage = ({ is_listed: isListed, preservation_value: value }: Found<"heritage">) => {
  const words = texts().home.risks.heritage;
  return `${words.short(isListed)}${value === null ? "" : words.shortValue(value)}`;
};
