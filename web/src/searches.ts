import { notifyManager, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { COLLECTION } from "./collection";
import { send, type Search, type StoredSearch } from "./api";
import { useDelayed } from "./useDelayed";

const KEY = ["searches"];

// Each change starts from the search on the page. By default the page hears of a change one timer tick later, and a
// second change within that tick would undo the first. A microtask always runs before the next event.
notifyManager.setScheduler(queueMicrotask);

/**
 * The stored searches. Another page or program can change one, and this page stores a whole search. So it reads
 * them again when the user comes back to it, or its next change would undo the change of the other.
 */
export const useSearches = () =>
  useQuery({
    queryKey: KEY,
    queryFn: () => send<StoredSearch[]>("/api/searches"),
    staleTime: Infinity,
    refetchOnWindowFocus: "always",
  });

/**
 * Adds, changes and deletes searches. A change shows at once.
 * It is stored a moment later, so that dragging a handle does not store every step.
 */
export function useSearchChanges() {
  const client = useQueryClient();
  const { later, cancel } = useDelayed();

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
    // An answer that is on its way does not have this change.
    void client.cancelQueries({ queryKey: KEY });
    client.setQueryData<StoredSearch[]>(KEY, (all = []) =>
      all.map((one) => (one.id === id ? { id, search } : one)),
    );
    later(id, () => {
      store.mutate({ id, search });
    });
  };

  return {
    change,
    add: add.mutateAsync,
    remove: (id: number) => {
      cancel(id);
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
