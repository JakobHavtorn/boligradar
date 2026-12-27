import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { send, type Region } from "../api";

/** Longitude and latitude. */
export type Point = [number, number];

/** The map file on this computer, and its download. */
export interface MapState {
  installed: { build: string; day: string; size: number } | null;
  /** In bytes. `total` is 0 until it is known. `null` when no download runs. */
  download: { done: number; total: number } | null;
  /** Why the last download failed. */
  problem: string | null;
}

/** A region of a search, as it stands on the map. */
export interface RegionBorders {
  name: string;
  /** The coordinates of a GeoJSON MultiPolygon. */
  borders: Point[][][];
  /** The postcodes and municipality codes without a known border. */
  missing: string[];
}

export interface Regions {
  regions: RegionBorders[];
  /** Must stand wherever the borders are shown. */
  credit: string;
}

const MAP = ["map"];
const POLL_EVERY = 500;

/** The state of the map file. While a download runs, it asks again. */
export function useMapFile() {
  const client = useQueryClient();
  const query = useQuery({
    queryKey: MAP,
    queryFn: () => send<MapState>("/api/map"),
    refetchInterval: ({ state }) => (state.data?.download ? POLL_EVERY : false),
  });
  const change = useMutation({
    mutationFn: (method: "POST" | "DELETE") => send<MapState>("/api/map/download", method),
    onSuccess: (state) => {
      client.setQueryData(MAP, state);
    },
  });
  return {
    state: query.data,
    error: query.error ?? change.error,
    download: () => {
      change.mutate("POST");
    },
    stop: () => {
      change.mutate("DELETE");
    },
  };
}

/** The borders of a stored search. They follow a change of its regions, and each step of a collection. */
export const useRegions = (search: number, regions: Region[]) =>
  useQuery({
    queryKey: ["regions", search, regions],
    queryFn: () => send<Regions>(`/api/searches/${search}/regions`),
  });
