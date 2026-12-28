import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { send } from "./api";
import { COLLECTION } from "./collection";

/** "unknown" when the service did not answer. Then the key can still be good. */
export type KeyState = "works" | "missing" | "refused" | "unknown";

export interface Key {
  id: string;
  name: string;
  /** What does not work without it. */
  without: string;
  cost: string;
  account_url: string;
  guide_url: string;
  steps: string[];
  /** What to know just after making one. */
  wait: string | null;
  /** Whether the day when it was made tells when it ends. */
  asks_made: boolean;
  state: KeyState;
  /** The last characters. The page never gets more of it. */
  tail: string | null;
  added: string | null;
  made: string | null;
  worked: string | null;
  ends: string | null;
  is_ending: boolean;
  is_hidden: boolean;
  /** A key that waits to replace this one. */
  new: { state: KeyState; tail: string | null } | null;
}

const KEYS = ["keys"];
const HOUR = 3_600_000;

export const useKeys = () =>
  useQuery({
    queryKey: KEYS,
    queryFn: () => send<Key[]>("/api/keys"),
    staleTime: HOUR,
    refetchInterval: HOUR,
  });

/** Does something with one key. The path comes after its name, such as "/test". */
export function useKeyChange(id: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ path = "", method, body }: { path?: string; method: string; body?: unknown }) =>
      send<Key>(`/api/keys/${id}${path}`, method, body),
    onSuccess: (now) => {
      client.setQueryData<Key[]>(KEYS, (all) => all?.map((one) => (one.id === id ? now : one)));
      void client.invalidateQueries({ queryKey: ["drawings"] });
      void client.invalidateQueries({ queryKey: COLLECTION });
    },
  });
}

/** Whether there is something to do about a key, in the order of how much it matters. */
export function troubleOf(key: Key): "refused" | "ending" | "missing" | null {
  if (key.state === "refused") return "refused";
  if (key.state === "missing") return key.is_hidden ? null : "missing";
  return key.is_ending ? "ending" : null;
}
