import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";

import { send, type Region, type Search } from "./api";
import type { Area, AreaView, CollectionView, RegionCoverage } from "./server";

export type { Area, RegionCoverage } from "./server";

/** How the last run for one area of a search went. */
export type AreaState = AreaView;

export type Collection = CollectionView;

/** What each index shows in the regions of a stored search. It follows the collection, like the homes. */
export const useCoverage = (search: number) =>
  useQuery({
    queryKey: ["evaluation", search, "coverage"],
    queryFn: () => send<RegionCoverage[]>(`/api/searches/${search}/coverage`),
  });

export const COLLECTION = ["collection"];

/**
 * Asks the server to collect the regions whose last run is more than 6 hours old: once when the page opens, and
 * each time that its tab comes back. The server starts no second collection beside one that runs.
 */
export function useCollectWhenDue() {
  const client = useQueryClient();
  useEffect(() => {
    const check = () => {
      if (document.visibilityState === "hidden") return;
      send<Collection>("/api/collection/due", "POST").then(
        (state) => client.setQueryData(COLLECTION, state),
        () => undefined, // The bar of the collection shows when the server does not answer.
      );
    };
    check();
    document.addEventListener("visibilitychange", check);
    return () => document.removeEventListener("visibilitychange", check);
  }, [client]);
}
const POLL_EVERY = 1_000;

/** The state of the collection. While one runs, it asks again each second, and the homes follow. */
export function useCollection() {
  const client = useQueryClient();
  const query = useQuery({
    queryKey: COLLECTION,
    queryFn: () => send<Collection>("/api/collection"),
    refetchInterval: ({ state }) => (state.data?.is_running ? POLL_EVERY : false),
  });
  const step = stepOf(query.data);
  useEffect(() => {
    void client.invalidateQueries({ queryKey: ["evaluation"] });
    void client.invalidateQueries({ queryKey: ["house"] });
    void client.invalidateQueries({ queryKey: ["regions"] });
  }, [client, step]);

  const start = useMutation({
    mutationFn: () => send<Collection>("/api/collection", "POST"),
    onSuccess: (state) => {
      client.setQueryData(COLLECTION, state);
    },
  });
  return { state: query.data, start: start.mutate, error: query.error ?? start.error };
}

/** Changes with each new home, and at the end of a run that was too short to be seen running. */
const stepOf = (state: Collection | undefined) =>
  JSON.stringify([state?.activity, state?.areas.map((one) => one.last_complete), state?.is_running]);

const has = (region: Region, { kind, code }: Area) =>
  (kind === "postcode" ? region.postcodes : region.municipalities).includes(code);

/** The states of the areas that a search covers. */
export const areasOf = (search: Search, all: AreaState[]) =>
  all.filter(({ area }) => search.regions.some((region) => has(region, area)));
