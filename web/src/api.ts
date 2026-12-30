import { queryOptions, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import type { HomeDocument } from "./documents";

export type HomeType =
  "house" | "terraced_house" | "apartment" | "holiday_home" | "cooperative_home" | "plot";
export type Kind = "number" | "category" | "yes_no";
export type Group = "home" | "costs" | "location" | "condition";
export type Op = "=" | "<=" | ">=" | "in" | "not_in";
export type IfUnknown = "flag" | "keep" | "exclude";
export type Value = number | string | boolean;

/** One entry of the field registry. The forms and tables of the page are built from it. */
export interface Field {
  key: string;
  label: string;
  kind: Kind;
  group: Group;
  unit: string;
  step: number;
  low: number;
  high: number;
  is_estimate: boolean;
  /** For a calculated value: the fields without which it is unknown. */
  needs: string[];
  options: string[];
  operators: Op[];
  /** Whether a number is always whole. */
  is_whole: boolean;
  /** For a percentage above or below other homes: which ones. */
  compared_with: "similar" | "postcode" | null;
  /** What the user must know to read the value. */
  note: string;
  /** Whether only a model that reads a text can give the value. */
  only_in_text: boolean;
  /** Whether only one type of home can have a value, such as the technical price of a cooperative home. */
  is_of_one_type: boolean;
  /** For a value from a model: how often it is right, or that nobody has measured it. */
  accuracy: string[];
  /** Whether a limit on it can easily hide a home by mistake. */
  is_uncertain: boolean;
}

export interface Catalogue {
  fields: Field[];
  municipalities: Record<string, string>;
  loan: LoanDefaults;
  /** The names of the household, from the settings. */
  people: string[];
}

export interface Region {
  name: string;
  postcodes: string[];
  municipalities: string[];
  /** What the user drew on the map. It decides which homes are inside, and the postcodes what to collect. */
  drawing: [number, number][] | null;
}

export interface Limit {
  field: string;
  op: Op;
  /** `null` means that the user has not set the limit yet. */
  value: number | boolean | string[] | null;
  if_unknown: IfUnknown;
}

/** Something nice to have. It has a value, or `ideal` and `worst`, or a `good` range. */
export interface Wish {
  field: string;
  /** From 1 to 5. */
  weight: number;
  op: Op;
  value: boolean | string[] | null;
  /** The percentage of the points for each option of a category that is good, but not the best. */
  partly: Record<string, number>;
  ideal: number | null;
  worst: number | null;
  good: [number, number] | null;
  zero: [number, number] | null;
}

export type LoanType = "fixed" | "f5" | "f3" | "f1";

/** What a search changes in the loan. `null` means the value from the settings. */
export interface LoanChoice {
  type: LoanType | null;
  term_years: number | null;
  /** Percent per year. */
  interest_rate: number | null;
  interest_rate_entered: string | null;
  tax_rate: number | null;
}

export interface Budget {
  cash: number | null;
  max_loan: number | null;
  max_monthly_cost: number | null;
  /** Whether the monthly cost has heating in it. */
  counts_heating: boolean;
  if_unknown: IfUnknown;
  loan: LoanChoice;
}

/** The loan from the settings. */
export interface LoanDefaults {
  type: LoanType;
  term_years: number;
  interest_rate: number;
  interest_rate_entered: string | null;
  tax_rate: number;
  /** Whose yearly limit counts. Above it, the tax value is 8 points lower. */
  tax_deduction: "one_person" | "couple";
}

export type PlaceKind = "shop" | "school" | "daycare" | "station";

/** A place where the household goes: a fixed one with a point, or the closest of a kind. */
export interface StopPlace {
  name: string;
  address: string;
  /** Longitude and latitude. */
  point: [number, number] | null;
  kind: PlaceKind | null;
  /** Whether an automatic one is the best for the trips, and not the closest to the home. */
  on_the_way: boolean;
  /** Whether an automatic school is the public school of the district of each home. */
  in_district?: boolean;
}

/** The public school whose district holds a home, for some grades. */
export interface SchoolDistrict {
  school: string;
  first_grade: string;
  last_grade: string;
}

export type TravelMode = "auto" | "bike" | "car" | "walk" | "transit";

export interface Trip {
  name: string;
  people: string[];
  /** Names of places, and "home". */
  stops: string[];
  times_per_week: number;
  mode: TravelMode;
  bike_max_km: number | null;
  /** By public transport: the time to arrive at the last stop, such as "08:00". */
  arrive_by: string;
}

export interface Travel {
  places: StopPlace[];
  trips: Trip[];
  bike_max_km: number;
  bike_speed: number;
  car_overhead_min: number;
}

export interface Search {
  name: string;
  regions: Region[];
  home_types: HomeType[];
  must: Limit[];
  wishes: Wish[];
  group_weights: Partial<Record<Group, number>>;
  budget: Budget;
  travel: Travel;
  sort: { field: string; descending: boolean };
  /** Whether a model reads its homes without a press. */
  reads_texts: boolean;
}

export interface StoredSearch {
  id: number;
  search: Search;
}

/**
 * A home as the API sends it. A value of `null` is unknown, which is different from "no". When its field is in
 * `not_applicable`, the home cannot have a value.
 */
export interface Home {
  id: number;
  street: string;
  postcode: string;
  city: string;
  home_type: HomeType;
  status: string;
  /** Whether we have read the listing's own page. Until then, an unknown value can still be on it. */
  is_read: boolean;
  values: Record<string, Value | null>;
  /** The fields that a listing normally states, and that we estimated for this home. */
  estimated: string[];
  /** The fields whose value a model read in a text. */
  from_model: string[];
  /** Those of them that the model saw in a photo, which is less certain. */
  from_photo: string[];
  /** The fields that this home cannot have, such as a plot for an apartment. */
  not_applicable: string[];
  /** For each field that compares the home with others. */
  comparisons: Record<string, Comparison>;
  /** Why each unknown value is unknown, by field. */
  reasons: Record<string, string>;
  /** Warnings that a good score must not hide. */
  red_flags: RedFlag[];
}

export interface RedFlag {
  key: string;
  label: string;
  reason: string;
}

/** What a percentage above or below other homes is based on. */
export interface Comparison {
  others: number;
}

/** A home that a price is compared with. */
export interface Neighbour {
  id: number;
  street: string;
  postcode: string;
  city: string;
  home_type: HomeType;
  /** The living area, or the size of a plot. */
  area: number;
  price_per_m2: number;
}

/** A limit that hides a home. */
export interface Failure {
  field: string;
  op: Op;
  limit: Limit["value"];
  /** `null` when it is unknown, and the user hides homes with an unknown value. */
  value: Value | null;
  /** The full value is unknown, but it is at least `value`. */
  is_least: boolean;
}

/** In points of 100. `points` is `null` when we know nothing about any wish. */
export interface Score {
  points: number | null;
  best: number;
}

export interface GroupScore {
  group: Group;
  most: number;
  points: number;
  unknown: number;
  parts: { field: string; most: number; points: number | null }[];
}

/** Something that happened to a home since the last visit. */
export interface Change {
  kind: "new" | "price" | "back" | "gone";
  /** How much the price went up. Negative when it fell. */
  amount: number | null;
}

/** Which homes of a search to show: those that fit, those with news, or those that the limits hide. */
export type Show = "matches" | "news" | "hidden";

export interface Row extends Home {
  /** Another home in the list may be the same one. */
  may_be_twice: boolean;
  news: Change[];
  /** `null` for a search without wishes. */
  score: Score | null;
  /** Labels of the limited fields that are unknown for this home. */
  unknown: string[];
  failures: Failure[];
}

/** What the map needs of a home. */
export interface Place {
  id: number;
  street: string;
  postcode: string;
  city: string;
  /** Longitude and latitude. `null` when we do not know where the home is. */
  point: [number, number] | null;
  score: Score | null;
}

export interface Amount {
  label: string;
  amount: number | null;
  /** The field without which the amount is unknown. */
  needs: string | null;
  /** Why the amount is unknown, when no field explains it. */
  why_unknown: string;
  is_estimate: boolean;
}

/** What one source states. */
export interface Stated {
  /** `null` when the user says it. */
  source: string | null;
  /** Whether a model read it in the text of this source. */
  /** `null` when the source states it in a field. */
  model_found_it_in: "text" | "photo" | null;
  value: Value;
  /** When we first read this value. */
  since: string;
}

/** One part of an estimate, in kr. per year. */
export interface EstimateLine {
  label: string;
  yearly: number;
  reason: string;
}

/** What a home costs with the budget of one search. */
export interface Costs {
  monthly: Amount[];
  monthly_total: number | null;
  monthly_known: number;
  monthly_missing: string[];
  /** What no amount can say. `quotes` has the listing's own words. */
  remarks: { label: string; text: string; quotes: string[]; is_known: boolean }[];
  maintenance: EstimateLine[];
  /** The fields that we did not know. */
  maintenance_missing: string[];
  heating: EstimateLine[];
  heating_missing: string[];
  /** Our estimate, also when the listing states the owner cost. */
  owner_cost: EstimateLine[];
  loan: number | null;
  purchase: Amount[];
  mortgage: number | null;
  /** The most that a mortgage may cover, as a part of the price. */
  mortgage_share: number | null;
  bank_loan: number | null;
}

/** An earlier sale of a home. */
export interface Sale {
  date: string;
  price: number;
  /** False for a sale that says little about the value. No calculation uses it. */
  is_normal: boolean;
  note: string;
}

export interface Notes {
  text: string;
  /** For the agent. */
  questions: { text: string; is_answered: boolean }[];
}

/** What a plan allows, as far as the register has it as numbers. `null` means "not stated there". */
export interface PlanRules {
  /** The most floor area, in percent of the land. */
  share: number | null;
  floors: number | null;
  height: number | null;
  zone: string | null;
  /** The part of the plan with the home. The numbers are of that part. */
  part: string | null;
  is_part_unknown: boolean;
  differs_by_use: boolean;
}

export interface LocalPlan {
  number: string;
  name: string;
  /** What the plan is for, in the words of the municipality. */
  use: string | null;
  /** When it came into force, or when the hearing about a proposal started. */
  since: string | null;
  /** The last day of the hearing about a proposal. */
  until: string | null;
  url: string | null;
  /** Only for an adopted plan at the home. */
  rules: PlanRules | null;
}

/** The answer of one register. `found` is `null` when it has nothing about the place. */
export interface Checked<T> {
  looked_up: string;
  found: T | null;
  /** Must stand wherever the data of the register is shown. */
  credit: string;
}

/** One building in the building register. `null` means "not stated". All areas are in m². */
export interface Building {
  kind: string;
  build_year: number | null;
  rebuilt_year: number | null;
  area: number | null;
  living_area: number | null;
  /** How much land it covers. */
  footprint: number | null;
  garage: number | null;
  carport: number | null;
  floors: number | null;
  walls: string | null;
  roof: string | null;
  heating: string | null;
  extra_heating: string | null;
}

/** Land that a region has registered. V1 is `suspected`, and V2 is `documented`. */
export interface SoilCase {
  number: string;
  name: string;
  statuses: ("suspected" | "documented")[];
  /** What documented contamination means for a house and its garden. */
  nuance: "f0" | "f1" | "f2" | null;
  /** Metres from the door to the nearest area. */
  distance: number;
  on_plot: boolean;
}

/** Where a step of 5 dB starts. `null` is below the first step of the map. */
export interface NoiseLevel {
  day: number | null;
  night: number | null;
  /** The loudest step by day within 50 m of the home. */
  nearby: number | null;
}

export type OpenWater = {
  type: "lake" | "stream";
  /** Metres from the plot. 0 for a lake on it, and for a stream at its edge. */
  distance: number;
  /** m² of a lake on the plot. */
  on_plot: number;
  is_protected: boolean;
};

export type NatureType = "lake" | "bog" | "meadow" | "salt_meadow" | "heath" | "grassland" | "unknown";

/** What the registers say about a home and its place. `null` is "not checked", and never "no risk". */
export interface Surroundings {
  /** Whether we know the place, because the address register found the home. */
  can_check: boolean;
  /** Whether the registers can say something about this home alone. */
  has_building: boolean;
  has_own_property: boolean;
  property: Checked<{
    /** The property number (BFE). `null` when several dwellings share the address. */
    number: number | null;
    /** The number of the property that has the land. */
    land_number: number;
    /** False for a condominium, and for a building on the land of another. */
    has_own_land: boolean;
    parcels: { number: string; district: string; area: number }[];
  }> | null;
  buildings: Checked<{
    unit: Record<"living_area" | "rooms" | "bathrooms" | "toilets", number | null>;
    /** The building with the home. An apartment shares it. */
    main: Building;
    basement: number;
    basement_to_live_in: number;
    used_attic: number;
    /** The other buildings on the home's own land. */
    others: Building[];
  }> | null;
  plans: Checked<{
    adopted: LocalPlan[];
    proposed: LocalPlan[];
    nearby: LocalPlan[];
    /** Within how many metres `nearby` looked. */
    near: number;
  }> | null;
  heritage: Checked<{ is_listed: boolean; preservation_value: number | null }> | null;
  /** The public school districts that hold the home, the youngest grades first. Empty when it is in none. */
  school_district: Checked<{ districts: SchoolDistrict[] }> | null;
  water: Checked<{
    hollow: { depth: number; rain: number } | null;
    threats: ("flood" | "erosion")[];
    /** Without any mark in the municipality, a missing mark tells nothing about the home. */
    municipality_has_marks: boolean;
  }> | null;
  soil: Checked<{
    /** On the plot and near it. */
    cases: SoilCase[];
    /** What "near" means, in metres. */
    near: number;
    in_classified_area: boolean;
    report_url: string | null;
  }> | null;
  /** The nature that the law protects (§ 3), as far as it is registered. */
  nature: Checked<{
    /** The largest first. `on_plot` is in m². */
    areas: { type: NatureType; on_plot: number }[];
    /** How much of the plot they cover together, in percent. */
    share: number;
    /** On the plot or at its edge. */
    has_stream: boolean;
    /** Within 100 m of the plot, and also on it. */
    types_nearby: NatureType[];
    has_stream_nearby: boolean;
  }> | null;
  /** The lakes and streams within 100 m of the plot, the nearest first. Small garden ponds are not on the map. */
  open_water: Checked<{ waters: OpenWater[] }> | null;
  noise: Checked<{
    road: NoiseLevel;
    /** False where the map has only the large roads. */
    all_roads_mapped: boolean;
    rail: NoiseLevel;
    airport: NoiseLevel;
  }> | null;
  valuation: Checked<{
    /** The year whose prices it has. */
    year: number;
    property_value: number;
    land_value: number;
    /** From before the reform, so that it says nothing about the tax. */
    is_from_old_system: boolean;
    /** An older valuation, moved to the prices of `year`. */
    is_indexed: boolean;
    has_own_land: boolean;
    /** Per mille, in `tax_year`. */
    land_tax_rate: number;
    tax_year: number;
  }> | null;
}

export type WayMode = "bike" | "car" | "walk" | "transit";

/** A whole trip with one mode. */
export interface Way {
  mode: WayMode;
  /** With the minutes to park, or to wait for the next line. */
  minutes: number;
  km: number;
  ferry: boolean;
  /** By public transport: the last time to leave, such as "07:41:00". */
  leaves: string | null;
  /** By public transport: no line is faster than the walk. */
  walk_only: boolean;
}

export interface TripOfHome {
  name: string;
  people: string[];
  stops: string[];
  times_per_week: number;
  chosen_mode: TravelMode;
  /** By public transport. */
  arrive_by: string;
  /** Null when there is no route. */
  way: Way | null;
  /** With the other mode, when Boligradar chose. */
  other: Way | null;
  /** What it adds to the week, in minutes for all people. */
  weekly: number;
}

/** The real place behind an automatic one, such as "daycare". A name is empty when the map has none. */
export interface ChosenPlace {
  place: string;
  kind: PlaceKind;
  name: string;
  point: [number, number];
  reason: "closest" | "on_the_way" | "by_user" | "in_district";
  /** The next best ones, with the minutes a week that each adds. */
  options: { name: string; point: [number, number]; difference: number | null }[];
}

export interface TravelOfHome {
  trips: TripOfHome[];
  chosen: ChosenPlace[];
  spots: { name: string; point: [number, number] }[];
}

/** One leg on the map. */
export interface RouteLine {
  mode: WayMode;
  points: [number, number][];
}

/** What a model read in a text, with the passage that proves it. */
export interface Fact {
  key: string;
  label: string;
  value: Value;
  quote: string;
  confidence: "high" | "medium" | "low";
}

/** One text about the home, as it is now, with what the model read in it. */
export interface ReadText {
  listing_id: number;
  source: string;
  text: string;
  /** `null` when nobody has read it. */
  read: string | null;
  model: string | null;
  /** Whether the text has changed since. */
  is_old: boolean;
  facts: Fact[];
  not_stated: string[];
  /** What the model claimed without a proof. */
  unverified: string[];
  /** What the agent changed in the text, by sentence, with the newest first. */
  changes: { since: string; removed: string[]; added: string[] }[];
}

/** What a model saw in one photo. */
export interface SeenFact {
  key: string;
  label: string;
  value: Value;
  confidence: "high" | "medium" | "low";
  /** The path of the file. `null` when it is gone. */
  photo: string | null;
  /** What the agent calls the photo. */
  caption: string | null;
  /** Whether nothing better states the fact. */
  counts: boolean;
}

export interface Photos {
  /** How many the listing has, and how many the model got. */
  offered: number;
  shown: number;
  looked: string | null;
  model: string | null;
  seen: SeenFact[];
  not_seen: string[];
  /** Whether the model can still learn something from them. */
  has_new: boolean;
}

export interface Reading {
  state: "idle" | "waiting" | "reading";
  problem: string | null;
  has_new_text: boolean;
  photos: Photos;
  texts: ReadText[];
  /** What the user says about the facts. `null` only rejects what the model read. */
  corrections: { key: string; label: string; value: Value | null }[];
  /** That the model suggests for the agent. */
  questions: string[];
}

/** A photo on the page of the seller, where the browser gets it. */
export interface ListingPhoto {
  url: string;
  /** What the agent calls it. */
  caption: string | null;
  is_floor_plan: boolean;
}

export interface House extends Home {
  photos: ListingPhoto[];
  reading: Reading;
  covered_parking: {
    kind: "garage" | "carport";
    area: number | null;
    /** Whether a listing or a register states it. Otherwise only the text names it. */
    is_stated: boolean;
    /** What the text says about it. The first fact proves that it is there. */
    facts: Fact[];
  }[];
  news: Change[];
  /** The seller's own listing, or an index's entry while we have none. */
  listing: {
    source: string;
    url: string;
    /** Whether the source sells the home itself, and so has its details. */
    own: boolean;
    agent: string | null;
    posted: string | null;
    /** Of the selling agent, when its page states one. */
    email: string | null;
    /** Of the selling agent, as an index shows it. */
    case_number: string | null;
  };
  /** Where else the home is for sale. */
  other_listings: {
    source: string;
    /** `null` for an index that shows a home of another agent, because it has no page of its own. */
    url: string | null;
    is_shown: boolean;
    /** The stored home that we combined with this one. The user can take it apart. */
    combined_from: number | null;
  }[];
  /** Homes that may be the same one, or that the user keeps apart. */
  related: {
    id: number;
    street: string;
    postcode: string;
    price: number | null;
    sources: string[];
    is_kept_apart: boolean;
  }[];
  address: {
    /** "not_looked_up" also when the register did not answer. Only "not_found" is an answer. */
    state: "found" | "not_found" | "not_looked_up";
    looked_up: string | null;
    municipality: string | null;
    /** For an apartment: whether we found its house number only. */
    is_whole_building: boolean;
    register_name: string;
    /** Must stand wherever the data of the register is shown. */
    credit: string;
    /** `source` is `null` when the register gives the position, and otherwise the listing's source. */
    position: { latitude: number; longitude: number; source: string | null } | null;
  };
  documents: HomeDocument[];
  surroundings: Surroundings;
  near: NearPlace[];
  /** Null without trips, or while we calculate. */
  travel: TravelOfHome | null;
  /** Whether some distances follow, so that the page asks again. */
  is_calculating: boolean;
  /**
   * By field: the value that counts, then the values of other sources that differ. Only price and living area
   * have others, and calculated fields are not in it.
   */
  stated: Record<string, Stated[]>;
  /** The homes behind each of `comparisons`, by field. The lowest price per m² comes first. */
  neighbours: Record<string, Neighbour[]>;
  prices: {
    since: string;
    price: number | null;
    status: string;
    /** The source that states the price. */
    source: string | null;
    /** How much the asking price went up. `null` also when only the source of the price is another one. */
    change: number | null;
  }[];
  /** The earlier ones, with the newest first. */
  sales: Sale[];
  /** The asking price beside the last normal sale. A share of 0.5 is 50% more than then. */
  since_last_sale: {
    date: string;
    price: number;
    difference: number;
    change: number;
    /** `null` for less than a year. */
    yearly: number | null;
    /** How much prices around the home rose in the same time. */
    market: number | null;
    /** The last quarter that counts, such as "2026K2". */
    market_until: string | null;
    market_credit: string;
  } | null;
  notes: Notes;
  score: Score | null;
  score_groups: GroupScore[];
  /** The newest first. */
  assessments: Assessment[];
  failures: Failure[];
  costs: Costs;
}

/** What a person thinks of a home. It has a rating, a text or both. */
export interface Opinion {
  /** 0 is no, 1 is maybe and 2 is yes. */
  rating: number | null;
  text: string;
}

export interface Assessment extends Opinion {
  id: string;
  person: string;
  /** `null` for a rating from before Boligradar kept the time. */
  written: string | null;
  changed: string | null;
}

export interface LimitEffect {
  ruled_out: number;
  unknown: number;
}

export interface Distribution {
  counts: number[];
  unknown: number;
  /** Homes that cannot have a value, such as a plot for an apartment. */
  not_applicable: number;
  low: number;
  high: number;
}

/** The nearest place of a kind. */
export interface NearPlace {
  /** The field with the distance. */
  field: string;
  /** Empty when the map has none. */
  name: string;
  km: number;
  /** In minutes. `null` when the distance is a straight line. */
  walk: number | null;
  bike: number | null;
  /** Whether the way has a ferry. The minutes leave out the wait. */
  ferry: boolean;
  /** Longitude and latitude. For an area, the nearest spot of its edge. `null` when the home lies in it. */
  point: [number, number] | null;
}

/** The homes for which distances are calculated now. While it is there, the page asks again. */
export interface Calculating {
  done: number;
  total: number;
}

export interface Evaluation {
  considered: number;
  order: number[];
  rows: Row[];
  /** All matching homes, in order. `rows` has only the first of them. */
  places: Place[];
  regions: number[];
  limits: LimitEffect[];
  /** Homes that would fit, and that left the market since the last visit. */
  gone: Row[];
  /** How many of the matching and gone homes have news. */
  news: number;
  budget: Record<"loan" | "monthly_cost", LimitEffect>;
  distributions: Record<string, Distribution>;
  calculates: Calculating | null;
}

export interface Median {
  field: string;
  /** `null` when too few homes have a known value. */
  value: number | null;
  known: number;
  unknown: number;
  not_applicable: number;
}

/** Homes that have something in common, such as a region or a range of build years. */
export interface HomeGroup {
  /** Names the group in the address of the page. */
  key: string;
  /** Unknown values have a group of their own, and so do homes to which the field does not apply. */
  membership: "known" | "unknown" | "not_applicable";
  /** The region, the option, or yes or no. */
  value: string | boolean | null;
  /** The first number in the group, and the first number above it. */
  low: number | null;
  high: number | null;
  /** Homes before the limits. */
  considered: number;
  /** The homes to show. `rows` has only the first of them. */
  count: number;
  rows: Row[];
  medians: Median[];
}

export interface Grouping {
  borders: number[];
  groups: HomeGroup[];
  calculates: Calculating | null;
}

/** What to group by: "region" or a field. Without borders, a number gets round ones. */
export interface GroupBy {
  by: string;
  borders: number[];
}

/** Sends a request, and turns an error answer into an `Error` with the reason that the API gives. */
/** In letters. The limit of browsers is 64 KB for all requests together, and a letter can need 3 bytes. */
const MOST_KEPT_ALIVE = 15_000;

export async function send<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const text = body === undefined ? undefined : JSON.stringify(body);
  return answerOf(path, {
    method,
    // So the last change arrives when the user closes the page. The browser refuses it for a long text.
    keepalive: method !== "GET" && (text?.length ?? 0) < MOST_KEPT_ALIVE,
    ...(text !== undefined && {
      body: text,
      headers: { "Content-Type": "application/json" },
    }),
  });
}

/** Sends the bytes of a file. */
export const sendFile = <T>(path: string, file: File) =>
  answerOf<T>(path, { method: "POST", body: file, headers: { "Content-Type": file.type } });

async function answerOf<T>(path: string, request: RequestInit): Promise<T> {
  const response = await fetch(path, request);
  const answer: unknown = response.status === 204 ? undefined : await response.json().catch(() => null);
  if (!response.ok) throw new Error(reasonOf(answer) ?? response.statusText);
  return answer as T;
}

function reasonOf(answer: unknown): string | null {
  if (!answer || typeof answer !== "object" || !("detail" in answer)) return null;
  const { detail } = answer;
  if (!Array.isArray(detail)) return String(detail);
  return detail
    .map((one: { loc: string[]; msg: string }) => `${one.loc.slice(1).join(" ")}: ${one.msg}`)
    .join("; ");
}

export const useCatalogue = () =>
  useQuery({
    queryKey: ["catalogue"],
    queryFn: () => send<Catalogue>("/api/catalogue"),
    staleTime: Infinity,
  });

const CALCULATES_EVERY = 2_000;

/** A home as one search sees it. */
export const houseQuery = (search: number, home: number) =>
  queryOptions({
    queryKey: ["house", search, home],
    queryFn: () => send<House>(`/api/searches/${search}/homes/${home}`),
    refetchInterval: ({ state: { data } }) =>
      data &&
      (data.is_calculating ||
        data.reading.state !== "idle" ||
        data.documents.some((one) => one.is_reading || (!one.reading && !one.problem)))
        ? CALCULATES_EVERY
        : false,
  });

/** Uses another place for this home. Null lets Boligradar choose again. */
export function usePlaceChoice(search: number, home: number, place: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (chosen: { name: string; point: [number, number] } | null) =>
      send(`/api/searches/${search}/homes/${home}/places/${encodeURIComponent(place)}`, "PUT", { chosen }),
    onSettled: () =>
      Promise.all(
        ["house", "evaluation", "groups", "routes"].map((key) =>
          client.invalidateQueries({ queryKey: [key] }),
        ),
      ),
  });
}

/** The ways of all trips from a home, to draw them on its map. */
export const useRoutes = (search: number, house: House) =>
  useQuery({
    queryKey: ["routes", search, house.id, house.travel],
    queryFn: () => send<RouteLine[]>(`/api/searches/${search}/homes/${house.id}/routes`),
    enabled: house.travel !== null,
  });

export const useHouse = (search: number, home: number) => useQuery(houseQuery(search, home));

/** The homes for a search. While a new answer is on its way, the old one stays. */
/** With `homes`, only those of them that match. The old answer stays only while it is about the same homes. */
export function useEvaluation(id: number, search: Search, rows: number, show: Show, homes?: number[]) {
  const chosen = homes?.join(",") ?? "";
  return useQuery({
    queryKey: ["evaluation", id, search, rows, show, chosen],
    queryFn: () => {
      const query = new URLSearchParams({ rows: String(rows), show, search_id: String(id) });
      for (const home of homes ?? []) query.append("homes_only", String(home));
      return send<Evaluation>(`/api/evaluate?${query}`, "POST", search);
    },
    placeholderData: (before, query) => (query?.queryKey[5] === chosen ? before : undefined),
    gcTime: 10_000,
    refetchInterval: ({ state }) => (state.data?.calculates ? CALCULATES_EVERY : false),
  });
}

interface GroupRequest extends GroupBy {
  /** In each group. With `only`, just that group has rows. */
  rows: number;
  only: string | null;
  show: Show;
}

/** The homes of a search in groups. The old answer stays only while the groups mean the same. */
export const useGroups = (id: number, search: Search, asked: GroupRequest | null) =>
  useQuery({
    queryKey: ["evaluation", id, "groups", asked?.by, search, asked],
    queryFn: () => {
      const { by = "", borders = [], rows = 0, only = null, show = "matches" } = asked ?? {};
      const query = new URLSearchParams({ by, rows: String(rows), show, search_id: String(id) });
      for (const border of borders) query.append("borders", String(border));
      if (only !== null) query.set("only", only);
      return send<Grouping>(`/api/groups?${query}`, "POST", search);
    },
    enabled: asked !== null,
    refetchInterval: ({ state }) => (state.data?.calculates ? CALCULATES_EVERY : false),
    placeholderData: (before, query) => (query?.queryKey[3] === asked?.by ? before : undefined),
    gcTime: 10_000,
  });

/** Adds, changes and removes what people think of a home. */
export function useAssessments(search: number, home: number) {
  const client = useQueryClient();
  const onSuccess = () =>
    Promise.all([
      client.invalidateQueries({ queryKey: ["house", search, home] }),
      client.invalidateQueries({ queryKey: ["evaluation", search] }),
    ]);
  const add = useMutation({
    mutationFn: (one: Opinion & { person: string }) =>
      send(`/api/searches/${search}/homes/${home}/assessments`, "POST", one),
    onSuccess,
  });
  const change = useMutation({
    mutationFn: ({ id, ...opinion }: Opinion & { id: string }) =>
      send(`/api/assessments/${id}`, "PUT", opinion),
    onSuccess,
  });
  const remove = useMutation({
    mutationFn: (id: string) => send(`/api/assessments/${id}`, "DELETE"),
    onSuccess,
  });
  return { add, change, remove };
}

/** Takes a combined home apart, or lets the addresses decide again. */
export function useApart() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ home, isApart }: { home: number; isApart: boolean }) =>
      send(`/api/homes/${home}/apart`, isApart ? "PUT" : "DELETE"),
    onSuccess: () =>
      Promise.all([
        client.invalidateQueries({ queryKey: ["house"] }),
        client.invalidateQueries({ queryKey: ["evaluation"] }),
      ]),
  });
}

/** Stores the notes of a home, and keeps them for the next time that the page shows it. */
export function useNotes(home: number) {
  const client = useQueryClient();
  const store = useMutation({ mutationFn: (notes: Notes) => send(`/api/homes/${home}/notes`, "PUT", notes) });
  const keep = (notes: Notes) => {
    client.setQueriesData<House>({ queryKey: ["house"] }, (house) =>
      house?.id === home ? { ...house, notes } : house,
    );
  };
  return { keep, store: store.mutate, error: store.error };
}

/** Stores what the user says about a fact. `undefined` takes it back. */
export function useCorrection(home: number) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ fact, value }: { fact: string; value: Value | null | undefined }) =>
      value === undefined
        ? send(`/api/homes/${home}/facts/${fact}`, "DELETE")
        : send(`/api/homes/${home}/facts/${fact}`, "PUT", { value }),
    onSettled: () => client.invalidateQueries(),
  });
}

/** Starts to read a home with the model, or stops it. */
export function useReading(home: number) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (action: "start" | "stop") =>
      send(`/api/homes/${home}/reading`, action === "start" ? "POST" : "DELETE"),
    onSettled: () => client.invalidateQueries({ queryKey: ["house"] }),
  });
}

/** Stores all earlier sales of a home. The page then reads the home again, because they change what it compares. */
export function useSales(home: number) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (sales: Sale[]) => send(`/api/homes/${home}/sales`, "PUT", sales),
    onSuccess: () => client.invalidateQueries({ queryKey: ["house"] }),
  });
}

/** Reads the sales in text that the user copied. It stores nothing. */
export const useReadSales = () =>
  useMutation({ mutationFn: (text: string) => send<Sale[]>("/api/sales/read", "POST", { text }) });

/** The user has seen the news of a search. */
export function useMarkSeen(search: number) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => send(`/api/searches/${search}/seen`, "POST"),
    onSuccess: () =>
      Promise.all([
        client.invalidateQueries({ queryKey: ["evaluation", search] }),
        client.invalidateQueries({ queryKey: ["house", search] }),
      ]),
  });
}
