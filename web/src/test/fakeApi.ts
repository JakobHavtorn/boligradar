import type { Asked, Exchange } from "../ask";
import type { Sentence } from "../api";
import type { Collection, RegionCoverage } from "../collection";
import type { Backup } from "../backup";
import type { Key } from "../keys";
import type { Language } from "../language";
import type { Waiting } from "../reports";
import type { LocalPlansState } from "../LocalPlans";
import type { MapState } from "../map/api";
import type { CheckedDrawing } from "../map/drawing";
import type { Suggestions } from "../editor/DescribeBox";
import type { Preparation } from "../ViewingSection";
import type { OwnQuestion } from "../ownQuestions";
import type { AutoReading, Consent, ModelState, Offer } from "../model";
import type { RoadState, TimetableState } from "../roads";
import type { Job } from "../work";
import type { OverlayView, TagBody, TagsView, DayOfReadingView } from "../server";
import { vi } from "vitest";

import type {
  House,
  Catalogue,
  Evaluation,
  Field,
  Grouping,
  HomeGroup,
  Region,
  RouteLine,
  Row,
  Search,
  StoredSearch,
  Notes,
  Opinion,
  Sale,
} from "../api";

/** The label of an invented field: a raw sentence holds the words that the page shows. */
export const words = (text: string): Sentence => ({ key: "raw", values: [text] });
export const none: Sentence = { key: "empty", values: [] };

const number = (key: string, label: string, changes: Partial<Field> = {}): Field => ({
  key,
  label: words(label),
  kind: "number",
  group: "home",
  unit: "m²",
  step: 5,
  low: 0,
  high: 300,
  is_estimate: false,
  needs: [],
  options: [],
  operators: ["<=", ">=", "="],
  is_whole: false,
  compared_with: null,
  note: none,
  help: [words(`About ${label}`), words("The listing states it.")],
  only_in_text: false,
  is_of_one_type: false,
  accuracy: [],
  is_uncertain: false,
  ...changes,
});

export const CATALOGUE: Catalogue = {
  fields: [
    number("price", "Price", { group: "costs", unit: "kr.", step: 50_000, high: 8_000_000 }),
    number("monthly_cost", "Monthly cost", {
      group: "costs",
      unit: "kr./month",
      is_estimate: true,
    }),
    number("price_per_m2", "Price per m²", { group: "costs", unit: "kr./m²" }),
    number("price_vs_similar", "Price beside similar homes", {
      group: "costs",
      unit: "%",
      low: -50,
      high: 50,
      is_whole: true,
      compared_with: "similar",
      note: words("The same type."),
      only_in_text: false,
      is_of_one_type: false,
      accuracy: [],
      is_uncertain: false,
    }),
    number("loan", "Loan", { group: "costs", unit: "kr.", is_estimate: true }),
    number("living_area", "Living area"),
    number("garage_area", "Garage"),
    number("maintenance", "Maintenance", { group: "costs", unit: "kr./month", is_estimate: true }),
    number("shop_distance", "Distance to supermarket", { group: "location", unit: "km" }),
    number("park_distance", "Distance to park", { group: "location", unit: "km" }),
    number("build_year", "Build year", { group: "condition", unit: "year" }),
    number("energy_label", "Energy label", {
      kind: "category",
      unit: "",
      options: ["A", "B", "C"],
      operators: ["in", "not_in"],
    }),
  ],
  municipalities: { "751": "Aarhus", "615": "Horsens" },
  loan: {
    type: "fixed",
    term_years: 30,
    interest_only_years: 0,
    most_interest_only_years: 10,
    rates: Object.fromEntries(
      (["fixed", "f5", "f3", "f1", "destr", "cibor"] as const).map((type) => [
        type,
        {
          interest_rate: type === "fixed" ? 4 : 3,
          contribution_rate: 0.6,
          interest_only_contribution_rate: 0.9,
          // The user entered the fixed rate. The others are the examples of a new settings file.
          entered: type === "fixed" ? "2026-06-01" : null,
          source: type === "fixed" ? "settings" : "example",
        },
      ]),
    ) as Catalogue["loan"]["rates"],
    tax_rate: 33.6,
    tax_deduction: "couple",
  },
  people: ["Ea", "Bo"],
};

export const SHAPE: [number, number][] = [
  [10, 56],
  [10.1, 56],
  [10.1, 56.1],
];

export const region = (changes: Partial<Region> = {}): Region => ({
  name: "A",
  postcodes: [],
  municipalities: [],
  drawing: null,
  ...changes,
});

export const search = (changes: Partial<Search> = {}): Search => ({
  name: "Test search",
  regions: [],
  home_types: ["house", "terraced_house"],
  must: [],
  wishes: [],
  group_weights: {},
  budget: {
    cash: null,
    max_loan: null,
    max_monthly_cost: null,
    counts_heating: true,
    if_unknown: "flag",
    loan: {
      type: null,
      term_years: null,
      interest_rate: null,
      interest_rate_entered: null,
      interest_only_years: null,
      tax_rate: null,
    },
  },
  travel: { places: [], trips: [], bike_max_km: 6, bike_speed: 18, car_overhead_min: 5 },
  reads_texts: false,
  sort: { field: "price", descending: false },
  perhaps_gone: "mark",
  ...changes,
});

export const row = (id: number, changes: Partial<Row> = {}): Row => ({
  id,
  street: `Prøvevej ${id}`,
  postcode: "8000",
  city: "Aarhus C",
  home_type: "house",
  status: "for_sale",
  perhaps_gone: false,
  is_read: true,
  read_by_model: false,
  values: {
    price: 3_250_000,
    living_area: 142,
    monthly_cost: 16_450.4,
    build_year: 1972,
    energy_label: null,
    price_vs_similar: -9,
  },
  estimated: [],
  from_model: [],
  from_photo: [],
  not_applicable: [],
  comparisons: { price_vs_similar: { others: 14 } },
  reasons: {},
  red_flags: [],
  news: [],
  score: null,
  may_be_twice: false,
  unknown: [],
  failures: [],
  outside: null,
  ...changes,
});

export const group = (key: string, changes: Partial<HomeGroup> = {}): HomeGroup => ({
  key,
  membership: "known",
  value: null,
  low: null,
  high: null,
  considered: changes.rows?.length ?? 0,
  count: changes.rows?.length ?? 0,
  rows: [],
  medians: [],
  ...changes,
});

/** What the page of a home shows, on top of its row. */
export const house = (home: Row, changes: Partial<House> = {}): House => ({
  ...home,
  documents: [],
  conflicts: [],
  missing_page: null,
  reading: {
    state: "idle",
    problem: null,
    read: null,
    model: null,
    is_old: false,
    news: [],
    photos_shown: 0,
    photos_offered: 0,
    photos_missed: 0,
    facts: [],
    not_stated: [],
    unverified: [],
    conflicts: [],
    questions: [],
    corrections: [],
    texts: [],
  },
  photos: [],
  score_groups: [],
  covered_parking: [],
  listing: {
    source: "danbolig",
    url: "https://listing.example/1",
    own: true,
    agent: null,
    posted: null,
    email: null,
    shop: null,
    case_number: null,
  },
  other_listings: [],
  related: [],
  address: {
    state: "not_looked_up",
    looked_up: null,
    municipality: null,
    is_whole_building: false,
    register_name: "Address register",
    credit: "Address credit",
    position: null,
  },
  surroundings: {
    can_check: false,
    has_building: true,
    has_own_property: true,
    property: null,
    buildings: null,
    plans: null,
    open_water: null,
    nature: null,
    heritage: null,
    water: null,
    soil: null,
    noise: null,
    valuation: null,
    school_district: null,
  },
  near: [],
  travel: null,
  is_calculating: false,
  stated: {},
  neighbours: {},
  prices: [],
  sales: [],
  since_last_sale: null,
  notes: { text: "", questions: [] },
  assessments: [],
  costs: {
    terms: {
      type: "fixed",
      term_years: 30,
      interest_only_years: 0,
      rates: {
        interest_rate: 4,
        contribution_rate: 0.6,
        interest_only_contribution_rate: 0.9,
        entered: "2026-06-01",
        source: "settings",
      },
    },
    payment: null,
    payment_after: null,
    payment_changes_in: null,
    monthly: [],
    monthly_total: null,
    monthly_known: 0,
    monthly_missing: [],
    remarks: [],
    maintenance: [],
    maintenance_missing: [],
    heating: [],
    heating_missing: [],
    owner_cost: [],
    loan: null,
    purchase: [],
    mortgage: null,
    mortgage_share: null,
    bank_loan: null,
  },
  ...changes,
});

/** An API in memory: it stores searches, and gives the same homes for each of them. */
export function fakeApi(
  searches: Search[],
  rows: Row[] = [row(1), row(2), row(3)],
  details: Partial<House> = {},
  /** The home that another home turned out to be. */
  sameAs: Record<number, number> = {},
) {
  const stored: StoredSearch[] = searches.map((one, index) => ({ id: index + 1, search: one }));
  const evaluated: Search[] = [];
  /** The query of each question for groups. */
  const grouped: string[] = [];
  /** How often the page asked to collect the regions that are due. */
  const dueChecks = { count: 0 };
  /** The watched folder, its waiting files, and what the page did with them. */
  const language: { code: Language | null } = { code: null };
  const reports = {
    folder: null as string | null,
    waiting: { files: [], homes: [], problem: null } as Waiting,
    confirmed: [] as unknown[],
    ignored: [] as number[],
  };
  const grouping: Grouping = { borders: [], groups: [], calculates: null };
  let asked: string | null = null;
  const collection: Collection = {
    is_running: false,
    activity: null,
    waiting: 0,
    problem: null,
    checking: null,
    register_problem: null,
    sources: ["danbolig"],
    areas: [],
  };

  const coverage: RegionCoverage[] = [];
  /** The homes that the user took apart, and those that the user allowed again. */
  const apart: string[] = [];
  /** The places that the user chose for a home, and the legs on its map. */
  const chosen: [place: string, body: unknown][] = [];
  const autoReading: AutoReading & Pick<DayOfReadingView, "at_once"> = {
    waiting: 0,
    skipped: 0,
    is_reading: false,
    read_today: 0,
    limit: 50,
    per_day: 50,
    at_once: 3,
    problem: null,
    until: null,
  };
  const own = { questions: [] as OwnQuestion[], similar: [] as Sentence[] };
  const described = {
    answer: { suggestions: [], not_expressible: [], left_to_user: [], refused: 0 } as Suggestions,
    asked: [] as object[],
  };
  const viewing = {
    last: null as Preparation | null,
    next: null as Preparation | null,
    asked: [] as object[],
  };
  /** Every conversation has the same questions. */
  const asking = { exchanges: [] as Exchange[], asked: [] as Asked[], paths: [] as string[] };
  const corrections: [fact: string, body: unknown][] = [];
  const routes: RouteLine[] = [];
  /** The tags of the user, with the favourite that always exists. */
  const tagged: TagsView = {
    tags: [{ id: 1, name: "Favourite", colour: "teal", is_favourite: true, homes: 0 }],
    homes: {},
  };
  const drawings = {
    problem: null as string | null,
    refusal: null as string | null,
    answer: {
      drawing: SHAPE,
      postcodes: ["8000", "8200"],
      new_postcodes: ["8200"],
      homes: 2,
      unplaced: 1,
    } as CheckedDrawing,
  };
  const places = { refusal: null as string | null };
  const key: Key = {
    id: "datafordeler",
    name: "Datafordeler",
    without: "New homes are not on the map.",
    cost: "Free",
    account_url: "https://account.example/",
    guide_url: "https://guide.example/",
    steps: ["Create a user."],
    wait: "A new key works after about 15 minutes.",
    asks_made: true,
    state: "works",
    tail: "1234",
    added: "2026-01-02T12:00:00Z",
    made: "2026-01-02",
    worked: "2026-06-01T12:00:00Z",
    ends: "2028-01-02",
    is_ending: false,
    is_hidden: false,
    new: null,
  };
  // What the service says about the next key that it gets.
  const keyService = { says: "works" as Key["state"] };
  const work: Job[] = [];
  const stopped: string[] = []; // the paths of all DELETE requests
  const backup: Backup = {
    last_made: "2026-06-01T12:00:00Z",
    problem: null,
    is_late: false,
    has_second: false,
    second_made: null,
    second_problem: null,
    second_is_late: false,
  };
  const localPlans: LocalPlansState = {
    is_on: false,
    waiting: 0,
    is_fetching: false,
    is_stopped: false,
    problem: null,
    fetched: 0,
    without_text: 0,
    failed: [],
  };
  const mapFile: MapState = { installed: null, download: null, problem: null };
  // The overlays of the map: what the server offers, and why one of them cannot load.
  const overlays = {
    problem: null as string | null,
    soil: {
      type: "FeatureCollection",
      features: [
        {
          type: "Feature",
          properties: {
            status: "suspected",
            number: "101-001",
            name: "Invented garage",
            report_url: "https://jord.example/report",
          },
          geometry: {
            type: "Polygon",
            coordinates: [
              [
                [10, 56],
                [10.01, 56],
                [10.01, 55.99],
                [10, 56],
              ],
            ],
          },
        },
      ],
    },
    all: [
      {
        id: "noise",
        kind: "tiles",
        credit: "Støj: Støjkortlægning 2022, Miljøstyrelsen",
        date: "2022",
        legend: [
          { key: "55", colour: "#fdfd00" },
          { key: "60", colour: "#fd9700" },
          { key: "65", colour: "#fd3100" },
          { key: "70", colour: "#9731ca" },
          { key: "75", colour: "#0065fd" },
        ],
        zoom: 0,
      },
      {
        id: "soil",
        kind: "shapes",
        credit: "Jordforurening: DKJord, Danmarks Miljøportal",
        date: null,
        legend: [
          { key: "suspected", colour: "#e0a020" },
          { key: "documented", colour: "#d03030" },
        ],
        zoom: 13,
      },
      {
        id: "flooding",
        kind: "shapes",
        credit: "Vand: MiljøGIS",
        date: null,
        legend: [
          { key: "hollow", colour: "#4090d0" },
          { key: "flood", colour: "#20a0a0" },
        ],
        zoom: 13,
      },
      {
        id: "nature",
        kind: "shapes",
        credit: "Beskyttet natur: Danmarks Arealinformation",
        date: null,
        legend: [{ key: "meadow", colour: "#60b060" }],
        zoom: 13,
      },
      {
        id: "aerial",
        kind: "tiles",
        credit: "Aerial photos: GeoDanmark",
        date: "2026",
        legend: [],
        zoom: 0,
      },
    ] as OverlayView[],
  };
  const model: ModelState = {
    sign_in: "claude-code",
    harness: "claude-code",
    account: { provider: "Anthropic", name: "ea@example.com" },
    is_on: false,
    fault: null,
    problem: null,
    until: null,
    reading: "small",
    assistant: "large",
    calls_today: 0,
    cost_today: 0,
  };
  const accounts: Offer[] = [
    {
      sign_in: "claude-code",
      harness: "claude-code",
      account: { provider: "Anthropic", name: "ea@example.com" },
      reading: "small",
      assistant: "large",
      models: ["small", "large"],
    },
    {
      sign_in: "opencode:home",
      harness: "opencode",
      account: { provider: "home", name: "bo@example.com" },
      reading: "",
      assistant: "",
      models: ["home/a", "home/b"],
    },
  ];
  const roads: RoadState = { installed: null, download: null, problem: null, credit: "© OpenStreetMap" };
  const timetables: TimetableState = {
    installed: null,
    download: null,
    problem: null,
    needs_roads: false,
    credit: "Timetables from Rejseplanen",
  };

  const answer = (path: string, method: string, body: Search): [status: number, body?: unknown] => {
    const id = Number(/\/(\d+)$/.exec(path)?.[1]);
    if (path === "/api/catalogue") return [200, CATALOGUE];
    if (path.startsWith("/api/tags") || /^\/api\/homes\/\d+\/tags\//.test(path))
      return answerTags(tagged, path, method, body);
    if (path.endsWith("/assessments")) {
      const all = details.assessments ?? [];
      const added = { id: `a${all.length + 1}`, written: "2026-01-02T10:00:00Z", changed: null };
      details.assessments = [{ ...added, ...(body as unknown as Opinion & { person: string }) }, ...all];
      return [204];
    }
    if (path.startsWith("/api/assessments/")) {
      const own = path.split("/").at(-1);
      details.assessments = (details.assessments ?? []).flatMap((one) => {
        if (one.id !== own) return [one];
        const changed = "2026-01-03T10:00:00Z";
        return method === "DELETE" ? [] : [{ ...one, ...(body as unknown as Opinion), changed }];
      });
      return [204];
    }
    if (path.endsWith("/coverage")) return [200, coverage];
    if (path.endsWith("/apart")) {
      apart.push(`${method} ${path}`);
      return [204];
    }
    if (path.endsWith("/sales")) {
      details.sales = body as unknown as Sale[];
      return [204];
    }
    if (path === "/api/sales/read") {
      return [200, [{ date: "2015-03-02", price: 2_000_000, is_normal: true, note: "" }]];
    }
    if (path.includes("/places/") && method === "PUT") {
      chosen.push([decodeURIComponent(path.split("/").at(-1) ?? ""), body]);
      return [204];
    }
    if (path.endsWith("/routes")) return [200, routes];
    if (path.includes("/facts/")) {
      corrections.push([path.split("/").at(-1) ?? "", body]);
      return [204];
    }
    if (path.endsWith("/reading")) {
      const before = details.reading ?? house(row(1)).reading;
      details.reading = { ...before, state: method === "POST" ? "reading" : "idle" };
      return [method === "POST" ? 202 : 204];
    }
    if (path === "/api/suggestions") {
      described.asked.push(body);
      return [200, described.answer];
    }
    if (path.startsWith("/api/own-questions/similar")) return [200, { labels: own.similar }];
    if (path.startsWith("/api/own-questions")) {
      if (method === "GET") return [200, own.questions];
      if (method === "DELETE") own.questions = own.questions.filter((one) => !path.endsWith(one.key));
      if (method === "POST") {
        // The page sends the name and the question as text; the server sends them back as sentences.
        const sent = body as unknown as { name: string; text: string };
        const added = { ...sent, name: words(sent.name), key: "own_new" };
        own.questions = [...own.questions, { ...added, yes: 0, no: 0, not_stated: 0, waiting: 0 }];
      }
      return [method === "POST" ? 201 : 204];
    }
    if (path.endsWith("/viewing")) {
      if (method === "POST") {
        viewing.asked.push(body);
        viewing.last = viewing.next;
      }
      return [200, viewing.last];
    }
    if (path.endsWith("/questions/current")) {
      asking.exchanges = asking.exchanges.map((one) => ({ ...one, state: "stopped" }));
      return [204];
    }
    if (path.endsWith("/questions")) {
      if (method === "GET") return [200, asking.exchanges];
      if (method === "POST") {
        asking.asked.push(body as unknown as Asked);
        asking.paths.push(path);
      }
      if (method === "DELETE") asking.exchanges = [];
      return [method === "POST" ? 202 : 204];
    }
    if (path.endsWith("/notes")) {
      details.notes = body as unknown as Notes;
      return [204];
    }
    if (path.includes("/homes/")) {
      const home = rows.find((one) => one.id === (sameAs[id] ?? id));
      return home
        ? [200, house(home, details)]
        : [404, { detail: { key: "error.no_such_home", values: [] } }];
    }
    if (path === "/api/work") return [200, work];
    if (path === "/api/backup") return [200, backup];
    if (path === "/api/readings/per-day") {
      if (method === "PUT") {
        const { per_day: chosen } = body as unknown as { per_day: number };
        autoReading.limit += chosen - autoReading.per_day; // The limit of the day follows the cap, as on the server.
        autoReading.per_day = chosen;
      }
      return [200, { per_day: autoReading.per_day }];
    }
    if (path === "/api/readings/more") {
      autoReading.limit += autoReading.per_day;
      return [204, null];
    }
    if (path === "/api/readings/at-once") {
      autoReading.at_once = (body as unknown as { homes: number }).homes;
      return [204, null];
    }
    if (path.endsWith("/readings")) return [200, autoReading];
    if (path === "/api/model/accounts") return [200, accounts];
    if (path.startsWith("/api/model")) {
      if (method === "PUT") {
        const { provider, name, ...choice } = body as unknown as Consent;
        Object.assign(model, choice, { is_on: true, account: { provider, name } });
      }
      if (method === "DELETE") model.is_on = false;
      return [200, { ...model }];
    }
    if (path === "/api/local-plans") {
      if (method !== "GET") localPlans.is_stopped = method === "DELETE";
      return [200, { ...localPlans }];
    }
    if (path === "/api/keys") return [200, [{ ...key }]];
    if (path.startsWith("/api/keys/")) {
      const sent = body as unknown as { key?: string; made?: string | null };
      if (path.endsWith("/hide")) key.is_hidden = true;
      else if (path.endsWith("/made")) Object.assign(key, { made: sent.made, ends: "2027-03-01" });
      else if (path.endsWith("/new")) {
        if (method === "POST") Object.assign(key, { tail: key.new?.tail, state: key.new?.state });
        key.new = null;
      } else if (path.endsWith("/test")) key.state = keyService.says;
      else if (method === "DELETE") Object.assign(key, { state: "missing", is_hidden: true });
      else if (key.state === "missing" || keyService.says === "works") {
        Object.assign(key, { state: keyService.says, tail: sent.key?.slice(-4), made: sent.made });
      } else key.new = { state: keyService.says, tail: sent.key?.slice(-4) ?? null };
      return [200, { ...key }];
    }
    if (path === "/api/places/find") {
      return places.refusal ? [404, { detail: places.refusal }] : [200, { point: [10.2, 56.15] }];
    }
    if (path === "/api/drawings") {
      if (method === "GET") return [200, { problem: drawings.problem }];
      return drawings.refusal ? [422, { detail: drawings.refusal }] : [200, drawings.answer];
    }
    if (path.startsWith("/api/roads/timetables")) {
      if (method === "POST") timetables.download = { done: 0, total: 0 };
      if (method === "DELETE") timetables.download = null;
      return [200, timetables];
    }
    if (path.startsWith("/api/roads")) {
      if (method === "POST") roads.download = { done: 500_000_000, total: 500_000_000 };
      if (method === "DELETE") roads.download = null;
      return [200, roads];
    }
    if (path.startsWith("/api/map")) {
      if (method === "POST") mapFile.download = { done: 100_000_000, total: 600_000_000 };
      if (method === "DELETE") mapFile.download = null;
      return [200, mapFile];
    }
    if (path === "/api/overlays") return [200, overlays.all];
    if (/^\/api\/overlays\/\w+\/tiles\//.test(path)) {
      // The page asks for a picture, which this invented service answers as a tile.
      return overlays.problem ? [503, { detail: overlays.problem }] : [204];
    }
    if (/^\/api\/overlays\/soil\/shapes\//.test(path)) return [200, overlays.soil];
    if (/^\/api\/overlays\/(flooding|nature)\/shapes\//.test(path)) {
      return [200, { type: "FeatureCollection", features: [] }];
    }
    if (path === "/api/regions") {
      const regions = (body as unknown as Region[]).map(({ name, postcodes, drawing }) => ({
        name,
        borders: drawing ? [[drawing]] : [],
        missing: drawing ? [] : postcodes,
      }));
      return [200, { credit: "Border credit", regions }];
    }
    if (path === "/api/language") {
      if (method === "PUT") language.code = (body as unknown as { code: Language }).code;
      return [200, language];
    }
    if (path === "/api/reports/folder") {
      if (method === "PUT") reports.folder = (body as unknown as { path: string | null }).path;
      return [200, { path: reports.folder }];
    }
    if (path === "/api/reports/waiting") return [200, reports.waiting];
    if (path.startsWith("/api/reports/waiting/")) {
      const id = Number(path.split("/").pop());
      if (method === "DELETE") reports.ignored.push(id);
      else reports.confirmed.push({ id, ...(body as object) });
      reports.waiting = { ...reports.waiting, files: reports.waiting.files.filter((one) => one.id !== id) };
      return [method === "DELETE" ? 204 : 201, method === "DELETE" ? null : 9];
    }
    if (path === "/api/collection/due") {
      dueChecks.count += 1;
      return [200, collection];
    }
    if (path === "/api/collection") {
      if (method === "POST") collection.is_running = true;
      return [method === "POST" ? 202 : 200, collection];
    }
    if (path.startsWith("/api/groups")) {
      grouped.push(path.slice(path.indexOf("?") + 1));
      return [200, grouping];
    }
    if (path.startsWith("/api/evaluate")) {
      evaluated.push(body);
      asked = new URL(path, "http://localhost").searchParams.get("show");
      const query = new URL(path, "http://localhost").searchParams;
      const only = query.getAll("homes_only").map(Number);
      // With a tag, only its homes show, however the search judges them.
      const tag = Number(query.get("tag"));
      const chosen =
        Number.isFinite(tag) && tag > 0 ? rows.filter((one) => tagged.homes[one.id]?.includes(tag)) : null;
      const shown = chosen ?? (only.length > 0 ? rows.filter(({ id }) => only.includes(id)) : rows);
      return [200, evaluationOf(body, shown, chosen !== null)];
    }
    if (path.endsWith("/seen")) {
      for (const one of rows) one.news = [];
      return [204];
    }
    if (method === "POST") {
      const made = { id: stored.length + 1, search: { ...search(), ...body } };
      stored.push(made);
      return [201, made];
    }
    const at = stored.findIndex((one) => one.id === id);
    if (method === "PUT") stored[at] = { id, search: body };
    if (method === "DELETE") stored.splice(at, 1);
    return method === "GET" ? [200, stored] : [204];
  };
  vi.stubGlobal("fetch", (path: string, options: RequestInit = {}) => {
    if (options.method === "DELETE") stopped.push(path);
    const body = typeof options.body === "string" ? (JSON.parse(options.body) as Search) : search();
    const [status, reply] = answer(path, options.method ?? "GET", body);
    return Promise.resolve(new Response(status === 204 ? null : JSON.stringify(reply), { status }));
  });
  return {
    language,
    stored,
    evaluated,
    grouped,
    dueChecks,
    reports,
    grouping,
    collection,
    coverage,
    apart,
    chosen,
    asking,
    own,
    described,
    viewing,
    corrections,
    notes: () => details.notes,
    autoReading,
    routes,
    mapFile,
    overlays,
    backup,
    work,
    stopped,
    roads,
    timetables,
    drawings,
    places,
    model,
    accounts,
    key,
    keyService,
    localPlans,
    tagged,
    asked: () => asked,
  };
}

function evaluationOf(body: Search, rows: Row[], marked = false): Evaluation {
  const here = marked ? rows : rows.filter((one) => one.status === "for_sale");
  const gone = marked ? [] : rows.filter((one) => one.status !== "for_sale");
  const spread = { counts: [1, 0, 2], unknown: 0, not_applicable: 0, low: 0, high: 300 };
  return {
    considered: rows.length,
    order: here.map((one) => one.id),
    rows: here,
    places: here.map(({ id, street, postcode, city, score, perhaps_gone }) => ({
      id,
      street,
      postcode,
      city,
      score,
      perhaps_gone,
      // The third home is one that nobody can place.
      point: id === 3 ? null : [10 + id / 100, 56],
    })),
    gone,
    news: rows.filter((one) => one.news.length > 0).length,
    regions: body.regions.map(() => 1),
    budget: { loan: { ruled_out: 1, unknown: 0 }, monthly_cost: { ruled_out: 5, unknown: 2 } },
    calculates: null,
    limits: body.must.map(() => ({ ruled_out: 4, unknown: 2 })),
    distributions: Object.fromEntries(CATALOGUE.fields.map((one) => [one.key, spread])),
  };
}

/** Stores tags as the server does, without its checks of names. */
function answerTags(tagged: TagsView, path: string, method: string, body: unknown): [number, unknown?] {
  const [, , kind, first, , second] = path.split("/");
  if (kind === "homes") {
    const [home, tag] = [Number(first), Number(second)];
    const before = tagged.homes[home] ?? [];
    const after = method === "PUT" ? [...new Set([...before, tag])] : before.filter((one) => one !== tag);
    if (after.length !== before.length) {
      tagged.tags = tagged.tags.map((one) =>
        one.id === tag ? { ...one, homes: one.homes + (after.length - before.length) } : one,
      );
    }
    tagged.homes[home] = after;
    return [204];
  }
  if (method === "GET") return [200, tagged];
  if (method === "POST") {
    const made = { id: tagged.tags.length + 1, is_favourite: false, homes: 0, ...(body as TagBody) };
    tagged.tags.push(made);
    return [201, made];
  }
  const id = Number(first);
  if (method === "PUT")
    tagged.tags = tagged.tags.map((one) => (one.id === id ? { ...one, ...(body as TagBody) } : one));
  if (method === "DELETE") tagged.tags = tagged.tags.filter((one) => one.id !== id);
  return [204];
}
