import { keepPreviousData, useQuery } from "@tanstack/react-query";

export type HomeType = "house" | "terraced_house";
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
  options: string[];
  operators: Op[];
}

export interface Catalogue {
  fields: Field[];
  municipalities: Record<string, string>;
}

export interface Region {
  name: string;
  postcodes: string[];
  municipalities: string[];
}

export interface Limit {
  field: string;
  op: Op;
  /** `null` means that the user has not set the limit yet. */
  value: number | boolean | string[] | null;
  if_unknown: IfUnknown;
}

export interface Search {
  name: string;
  regions: Region[];
  home_types: HomeType[];
  must: Limit[];
  sort: { field: string; descending: boolean };
}

export interface StoredSearch {
  id: number;
  search: Search;
}

/** A home as the API sends it. A value of `null` means "not stated", which is different from "no". */
export interface Home {
  id: number;
  street: string;
  postcode: string;
  city: string;
  home_type: HomeType;
  values: Record<string, Value | null>;
}

export interface Row extends Home {
  /** Labels of the limited fields that are unknown for this home. */
  unknown: string[];
}

export interface Distribution {
  counts: number[];
  unknown: number;
  low: number;
  high: number;
}

export interface Evaluation {
  considered: number;
  order: number[];
  rows: Row[];
  regions: number[];
  limits: { ruled_out: number; unknown: number }[];
  distributions: Record<string, Distribution>;
}

/** Sends a request, and turns an error answer into an `Error` with the reason that the API gives. */
export async function send<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const response = await fetch(path, {
    method,
    ...(body !== undefined && {
      body: JSON.stringify(body),
      headers: { "Content-Type": "application/json" },
    }),
  });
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

export const useHome = (id: number) =>
  useQuery({ queryKey: ["home", id], queryFn: () => send<Home>(`/api/homes/${id}`) });

/** The homes for a search. While a new answer is on its way, the old one stays. */
export const useEvaluation = (search: Search, rows: number) =>
  useQuery({
    queryKey: ["evaluation", search, rows],
    queryFn: () => send<Evaluation>(`/api/evaluate?rows=${rows}`, "POST", search),
    placeholderData: keepPreviousData,
    gcTime: 10_000,
  });
