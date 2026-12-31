import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { send } from "./api";
import { COLLECTION } from "./collection";
import type { KeyView } from "./server";

export type { KeyState } from "./server";

export type Key = KeyView;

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
