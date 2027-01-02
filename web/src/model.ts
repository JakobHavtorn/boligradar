import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";

import { send } from "./api";
import { OWN_QUESTIONS } from "./ownQuestions";
import { WORK } from "./work";
import type { AccountView, AutoReadingView, DayOfReadingView, ModelView, OfferView } from "./server";

/** Who gets the data. */
export type Account = AccountView;

/** The language model, and the program that runs it. */
export type ModelState = ModelView;

/** An account on this computer that the user can choose. */
export type Offer = OfferView;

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
export type AutoReading = AutoReadingView;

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

/** What the model read today, for all searches together, and how many homes it reads at once. */
export type DayOfReading = DayOfReadingView;

const DAY = [...READINGS, "today"];
const PER_DAY = [...READINGS, "per-day"];

export const useDayOfReading = (isModelOn: boolean) =>
  useQuery({
    queryKey: DAY,
    queryFn: () => send<DayOfReading>("/api/readings"),
    enabled: isModelOn,
    refetchInterval: READS_EVERY,
  });

/** Chooses how many homes the model reads at the same time. The choice counts in place of the settings. */
export function useAtOnce() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (homes: number) => send("/api/readings/at-once", "PUT", { homes }),
    onSettled: () => client.invalidateQueries({ queryKey: READINGS }),
  });
}

/** How many homes the model may read by itself each day: what the page chose, or else the setting. */
export interface PerDay {
  per_day: number;
}

export const usePerDay = () =>
  useQuery({ queryKey: PER_DAY, queryFn: () => send<PerDay>("/api/readings/per-day") });

/** Chooses how many homes the model reads by itself each day. The page shows the new cap at once. */
export function useSetPerDay() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (perDay: number) => send<PerDay>("/api/readings/per-day", "PUT", { per_day: perDay }),
    onSuccess: (view) => {
      client.setQueryData(PER_DAY, view);
      void client.invalidateQueries({ queryKey: DAY });
    },
  });
}

/** Raises the limit of today by as many homes as a day has. The list of activity then says what runs. */
export function useMoreReadings() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => send("/api/readings/more", "POST"),
    onSettled: () =>
      Promise.all([
        client.invalidateQueries({ queryKey: READINGS }),
        client.invalidateQueries({ queryKey: WORK }),
      ]),
  });
}
