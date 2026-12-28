import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { send } from "./api";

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
