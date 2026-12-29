import type { Checked, House, NoiseLevel, Surroundings } from "./api";
import { formatNumber } from "./format";
import { noiseStep } from "./noise";
import { upperFirst } from "./unknown";

/** `checked` never means "no risk". It means that a register gave an answer without a warning. */
export type RiskState = "warning" | "checked" | "unknown";

export interface Risk {
  key: "water" | "soil" | "noise" | "plans" | "heritage";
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
  heritage: [],
};

type Found<Key extends Risk["key"]> = NonNullable<NonNullable<Surroundings[Key]>["found"]>;

/** What each register says about the place of a home. */
export function risksOf({ surroundings, red_flags: flags }: House): Risk[] {
  const { water, soil, noise, plans, heritage } = surroundings;
  const risk = <T>(key: Risk["key"], name: string, answer: Checked<T> | null, tell: (found: T) => string) => {
    if (!answer) return { key, name, state: "unknown", short: "Not checked yet" } as const;
    if (!answer.found) {
      return { key, name, state: "unknown", short: "The register does not have this home" } as const;
    }
    const isWarned = flags.some((flag) => FLAGS[key].includes(flag.key));
    return { key, name, state: isWarned ? "warning" : "checked", short: tell(answer.found) } as const;
  };
  return [
    risk("water", "Water", water, tellWater),
    risk("soil", "Contaminated soil", soil, tellSoil),
    risk("noise", "Noise", noise, tellNoise),
    risk("plans", "Local plans", plans, tellPlans),
    risk("heritage", "Protection", heritage, tellHeritage),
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

const tellHeritage = ({ is_listed: isListed, preservation_value: value }: Found<"heritage">) =>
  `${isListed ? "Listed (fredet)" : "Not listed"}${value === null ? "" : `, preservation value ${value}`}`;
