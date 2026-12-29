import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";

import { send } from "./api";
import { OWN_QUESTIONS } from "./ownQuestions";

/** Who gets the data. */
export interface Account {
  provider: string;
  name: string;
}

/** The language model, and the program that runs it. */
export interface ModelState {
  /** Which one of the accounts on this computer. */
  sign_in: string;
  harness: string;
  /** `null` when the program cannot be used. `problem` says why. */
  account: Account | null;
  is_on: boolean;
  fault: string | null;
  problem: string | null;
  until: string | null;
  /** The model that reads homes, and the one that answers questions. */
  reading: string;
  assistant: string;
  calls_today: number;
  /** In dollars, at list price. */
  cost_today: number;
}

/** An account on this computer that the user can choose. */
export interface Offer {
  sign_in: string;
  harness: string;
  account: Account;
  /** Empty when the user has to choose a model. */
  reading: string;
  assistant: string;
  models: string[];
}

export const MODEL = ["model"];

/** The programs need some seconds to say which accounts they have. */
export const useAccounts = () =>
  useQuery({ queryKey: ["model-accounts"], queryFn: () => send<Offer[]>("/api/model/accounts") });

export const useModel = () => useQuery({ queryKey: MODEL, queryFn: () => send<ModelState>("/api/model") });

/** What the user allows: an account, its sign-in and the models. */
export type Consent = Account & Pick<Offer, "sign_in" | "reading" | "assistant">;

/** Allows an account and chooses it, or switches the model off with `null`. */
export function useModelSwitch() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (consent: Consent | null) =>
      send<ModelState>("/api/model/consent", consent ? "PUT" : "DELETE", consent ?? undefined),
    onSuccess: (state) => {
      client.setQueryData(MODEL, state);
    },
    onError: () => client.invalidateQueries({ queryKey: MODEL }),
  });
}

/** How far the readings without a press are, for one search. */
export interface AutoReading {
  waiting: number;
  /** Homes whose reading failed, or that the user stopped. They do not count as waiting. */
  skipped: number;
  is_reading: boolean;
  /** For all searches together. */
  read_today: number;
  /** Of today, with what the user allowed above `per_day`. */
  limit: number;
  per_day: number;
  problem: string | null;
  until: string | null;
}

const READINGS = ["readings"];
const READS_EVERY = 5_000;

/** The readings of a search. While it is on, it asks again, and the homes follow. */
export function useAutoReading(search: number, isModelOn: boolean, isOn: boolean) {
  const client = useQueryClient();
  const key = [...READINGS, search, isOn];
  const { data: state } = useQuery({
    queryKey: key,
    queryFn: () => send<AutoReading>(`/api/searches/${search}/readings`),
    enabled: isModelOn,
    refetchInterval: isOn ? READS_EVERY : false,
  });
  const waiting = state?.waiting;
  useEffect(() => {
    void client.invalidateQueries({ queryKey: ["evaluation"] });
    void client.invalidateQueries({ queryKey: OWN_QUESTIONS });
  }, [client, waiting]);
  const { mutate } = useMutation({
    mutationFn: () => send(`/api/searches/${search}/readings`, "POST"),
    onSettled: () => client.invalidateQueries({ queryKey: key }),
  });
  return { state, tryAgain: mutate };
}

/** What the model read today, for all searches together. */
export type DayOfReading = Pick<AutoReading, "waiting" | "read_today" | "limit" | "per_day">;

export const useDayOfReading = (isModelOn: boolean) =>
  useQuery({
    queryKey: [...READINGS, "today"],
    queryFn: () => send<DayOfReading>("/api/readings"),
    enabled: isModelOn,
    refetchInterval: READS_EVERY,
  });

/** Raises the limit of today by as many homes as a day has. */
export function useMoreReadings() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => send("/api/readings/more", "POST"),
    onSettled: () => client.invalidateQueries({ queryKey: READINGS }),
  });
}
