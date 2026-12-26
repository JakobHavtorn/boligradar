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
  loan: LoanDefaults;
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
}

export interface Search {
  name: string;
  regions: Region[];
  home_types: HomeType[];
  must: Limit[];
  budget: Budget;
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

/** A limit that hides a home. */
export interface Failure {
  field: string;
  op: Op;
  limit: Limit["value"];
  over_by: number | null;
}

export interface Row extends Home {
  /** Labels of the limited fields that are unknown for this home. */
  unknown: string[];
  failures: Failure[];
}

export interface Amount {
  label: string;
  amount: number | null;
  is_estimate: boolean;
}

/** What a home costs with the budget of one search. */
export interface Costs {
  monthly: Amount[];
  monthly_total: number | null;
  monthly_known: number;
  monthly_missing: string[];
  not_counted: string[];
  purchase: Amount[];
  mortgage: number | null;
  bank_loan: number | null;
}

export interface House extends Home {
  failures: Failure[];
  costs: Costs;
}

export interface LimitEffect {
  ruled_out: number;
  unknown: number;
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
  limits: LimitEffect[];
  budget: Record<"loan" | "monthly_cost", LimitEffect>;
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

/** A home as one search sees it. */
export const useHouse = (search: number, home: number) =>
  useQuery({
    queryKey: ["house", search, home],
    queryFn: () => send<House>(`/api/searches/${search}/homes/${home}`),
  });

/** The homes for a search. While a new answer is on its way, the old one stays. */
export const useEvaluation = (search: Search, rows: number, hidden: boolean) =>
  useQuery({
    queryKey: ["evaluation", search, rows, hidden],
    queryFn: () => send<Evaluation>(`/api/evaluate?rows=${rows}&hidden=${hidden}`, "POST", search),
    placeholderData: keepPreviousData,
    gcTime: 10_000,
  });
