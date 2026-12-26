import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef } from "react";

import { COLLECTION } from "./collection";
import { send, type Search, type StoredSearch } from "./api";

const KEY = ["searches"];
const SAVE_AFTER = 400;

export const useSearches = () =>
  useQuery({ queryKey: KEY, queryFn: () => send<StoredSearch[]>("/api/searches"), staleTime: Infinity });

/**
 * Adds, changes and deletes searches. A change shows at once.
 * It is stored a moment later, so that dragging a handle does not store every step.
 */
export function useSearchChanges() {
  const client = useQueryClient();
  const waiting = useRef(new Map<number, () => void>());

  const store = useMutation({
    mutationFn: ({ id, search }: StoredSearch) => send(`/api/searches/${id}`, "PUT", search),
    // A new region starts a collection.
    onSuccess: () => client.invalidateQueries({ queryKey: COLLECTION }),
  });
  const add = useMutation({
    mutationFn: (search: Search | Pick<Search, "name">) =>
      send<StoredSearch>("/api/searches", "POST", search),
    onSuccess: (made) => {
      client.setQueryData<StoredSearch[]>(KEY, (all = []) => [...all, made]);
      void client.invalidateQueries({ queryKey: COLLECTION });
    },
  });
  const remove = useMutation({
    mutationFn: (id: number) => send(`/api/searches/${id}`, "DELETE"),
    onSuccess: (_, id) => {
      client.setQueryData<StoredSearch[]>(KEY, (all = []) => all.filter((one) => one.id !== id));
    },
  });

  const change = (id: number, search: Search) => {
    client.setQueryData<StoredSearch[]>(KEY, (all = []) =>
      all.map((one) => (one.id === id ? { id, search } : one)),
    );
    window.clearTimeout(timers.current.get(id));
    const storeNow = () => {
      window.clearTimeout(timers.current.get(id));
      waiting.current.delete(id);
      store.mutate({ id, search });
    };
    waiting.current.set(id, storeNow);
    timers.current.set(id, window.setTimeout(storeNow, SAVE_AFTER));
  };
  const timers = useRef(new Map<number, number>());

  // Nothing gets lost when the user closes the page right after a change.
  useEffect(() => {
    const storeAll = () => {
      for (const storeNow of [...waiting.current.values()]) storeNow();
    };
    window.addEventListener("pagehide", storeAll);
    return () => {
      window.removeEventListener("pagehide", storeAll);
    };
  }, []);

  return {
    change,
    add: add.mutateAsync,
    remove: (id: number) => {
      window.clearTimeout(timers.current.get(id));
      waiting.current.delete(id);
      return remove.mutateAsync(id);
    },
    error: store.error ?? add.error ?? remove.error,
  };
}

/** A name that no search has yet, such as "New search 2". */
export function freeName(wanted: string, all: StoredSearch[]): string {
  const taken = new Set(all.map((one) => one.search.name));
  let name = wanted;
  for (let number = 2; taken.has(name); number += 1) name = `${wanted} ${number}`;
  return name;
}
