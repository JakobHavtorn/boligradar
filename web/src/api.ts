import { queryOptions, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { write } from "./texts";

import type {
  AmountView,
  CatalogueView,
  ChangeView,
  ChosenView,
  ComparisonView,
  CostsView,
  DistributionView,
  EstimateLineView,
  EvaluationView,
  FactView,
  FailureView,
  FieldView,
  GroupScoreView,
  GroupView,
  GroupingView,
  HouseView,
  LimitView,
  LoanView,
  MedianView,
  NearPlaceView,
  NeighbourView,
  Photo,
  PhotosView,
  PlaceView,
  ProgressView,
  ReadTextView,
  ReadingView,
  RedFlagView,
  RouteView,
  RowView,
  ScoreView,
  SearchView,
  SeenView,
  StatedView,
  Notes,
  Opinion,
  Sale,
  Search,
  StopPlace,
  SurroundingsView,
  TravelView,
  TripView,
  WayView,
} from "./server";

export type {
  Assessment,
  Budget,
  Building,
  Group,
  HomeType,
  IfUnknown,
  Kind,
  Limit,
  LoanChoice,
  LoanType,
  LocalPlan,
  NatureType,
  NoiseLevel,
  Notes,
  Op,
  OpenWater,
  Opinion,
  PerhapsGone,
  PlanRules,
  Region,
  Sale,
  SchoolDistrict,
  Search,
  SoilCase,
  StopPlace,
  Travel,
  TravelMode,
  Trip,
  Wish,
} from "./server";

export type Value = number | string | boolean;

/** A sentence of the server: the key and the values. The page holds the words of both languages. */
export type Sentence = import("./server").Sentence;
export type TextKey = import("./server").TextKey;

/** One entry of the field registry. The forms and tables of the page are built from it. */
export type Field = FieldView;

export type Catalogue = CatalogueView;

/** The loan from the settings. */
export type LoanDefaults = LoanView;

/** The kinds that Boligradar can choose a place of. */
export type PlaceKind = NonNullable<StopPlace["kind"]>;

export type StoredSearch = SearchView;

/**
 * A home as the API sends it. A value of `null` is unknown, which is different from "no". When its field is in
 * `not_applicable`, the home cannot have a value.
 */
export type Home = Omit<RowView, "news" | "score" | "may_be_twice" | "unknown" | "failures" | "outside">;

export type RedFlag = RedFlagView;

/** What a percentage above or below other homes is based on. */
export type Comparison = ComparisonView;

/** A home that a price is compared with. */
export type Neighbour = NeighbourView;

/** A limit that hides a home. */
export type Failure = FailureView;

/** In points of 100. `points` is `null` when we know nothing about any wish. */
export type Score = ScoreView;

export type GroupScore = GroupScoreView;

/** Something that happened to a home since the last visit. */
export type Change = ChangeView;

/** Which homes of a search to show: those that fit, those with news, or those that the limits hide. */
export type Show = "matches" | "news" | "hidden";

export type Row = RowView;

/** What the map needs of a home. */
export type Place = PlaceView;

export type Amount = AmountView;

/** What one source states. */
export type Stated = StatedView;

/** One part of an estimate, in kr. per year. */
export type EstimateLine = EstimateLineView;

/** What a home costs with the budget of one search. */
export type Costs = CostsView;

/** The answer of one register. `found` is `null` when it has nothing about the place. */
export interface Checked<T> {
  looked_up: string;
  found: T | null;
  /** Must stand wherever the data of the register is shown. */
  credit: string;
}

/** What the registers say about a home and its place. `null` is "not checked", and never "no risk". */
export type Surroundings = SurroundingsView;

export type WayMode = WayView["mode"];

/** A whole trip with one mode. */
export type Way = WayView;

export type TripOfHome = TripView;

/** The real place behind an automatic one, such as "daycare". A name is empty when the map has none. */
export type ChosenPlace = ChosenView;

export type TravelOfHome = TravelView;

/** One leg on the map. */
export type RouteLine = RouteView;

/** What a model read in a text, with the passage that proves it. */
export type Fact = FactView;

/** One text about the home, as it is now, with what the model read in it. */
export type ReadText = ReadTextView;

/** What a model saw in one photo. */
export type SeenFact = SeenView;

export type Photos = PhotosView;

export type Reading = ReadingView;

/** A photo on the page of the seller, where the browser gets it. */
export type ListingPhoto = Photo;

export type House = HouseView;

export type LimitEffect = LimitView;

export type Distribution = DistributionView;

/** The nearest place of a kind. */
export type NearPlace = NearPlaceView;

/** The homes for which distances are calculated now. While it is there, the page asks again. */
export type Calculating = ProgressView;

export type Evaluation = EvaluationView;

export type Median = MedianView;

/** Homes that have something in common, such as a region or a range of build years. */
export type HomeGroup = GroupView;

export type Grouping = GroupingView;

/** What to group by: "region" or a field. Without borders, a number gets round ones. */
export interface GroupBy {
  by: string;
  borders: number[];
}

/** In letters. The limit of browsers is 64 KB for all requests together, and a letter can need 3 bytes. */
const MOST_KEPT_ALIVE = 15_000;

/** Sends a request, and turns an error answer into an `Error` with the reason that the API gives. */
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
  if (!Array.isArray(detail)) {
    // A sentence of the server: write it in the language of the page.
    return typeof detail === "object" && detail !== null && "key" in detail
      ? write(detail as Sentence)
      : String(detail);
  }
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
/** With `mark`, the tag of the user that the homes must have. They show however the search judges them. */
export function useEvaluation(
  id: number,
  search: Search,
  rows: number,
  show: Show,
  homes?: number[],
  mark?: number,
) {
  const chosen = homes?.join(",") ?? "";
  const tag = mark ?? 0;
  return useQuery({
    queryKey: ["evaluation", id, search, rows, show, chosen, tag],
    queryFn: () => {
      const query = new URLSearchParams({ rows: String(rows), show, search_id: String(id) });
      if (mark !== undefined) query.set("tag", String(mark));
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
