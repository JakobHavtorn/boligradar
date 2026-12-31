import { useQuery } from "@tanstack/react-query";

import { send, type Region } from "../api";
import { useDownload } from "../downloads";
import type { MapView, RegionView, RegionsView } from "../server";

/** Longitude and latitude. */
export type Point = [number, number];

/** The map file on this computer, and its download. */
export type MapState = MapView;

/** A region of a search, as it stands on the map. */
export type RegionBorders = RegionView;

export type Regions = RegionsView;

export const useMapFile = () => useDownload<MapState>("map");

/** The borders of regions, also of one that is not stored yet. They follow each step of a collection. */
export const useRegions = (regions: Region[]) =>
  useQuery({
    queryKey: ["regions", regions],
    queryFn: () => send<Regions>("/api/regions", "POST", regions),
  });
