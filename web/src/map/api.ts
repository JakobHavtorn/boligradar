import { useQuery } from "@tanstack/react-query";

import { send, type Region } from "../api";
import { useDownload, type DownloadState } from "../downloads";

/** Longitude and latitude. */
export type Point = [number, number];

/** The map file on this computer, and its download. */
export type MapState = DownloadState<{ build: string; day: string; size: number }>;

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

export const useMapFile = () => useDownload<MapState>("map");

/** The borders of regions, also of one that is not stored yet. They follow each step of a collection. */
export const useRegions = (regions: Region[]) =>
  useQuery({
    queryKey: ["regions", regions],
    queryFn: () => send<Regions>("/api/regions", "POST", regions),
  });
