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

export const MODEL = ["model"];

export const useModel = () => useQuery({ queryKey: MODEL, queryFn: () => send<ModelState>("/api/model") });

/** Allows an account, or switches the model off with `null`. */
export function useModelSwitch() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (account: Account | null) =>
      send<ModelState>("/api/model/consent", account ? "PUT" : "DELETE", account ?? undefined),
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
  limit: number;
  problem: string | null;
  until: string | null;
}

const READS_EVERY = 5_000;

/** The readings of a search. While it is on, it asks again, and the homes follow. */
export function useAutoReading(search: number, isModelOn: boolean, isOn: boolean) {
  const client = useQueryClient();
  const key = ["readings", search, isOn];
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
