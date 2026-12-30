import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef } from "react";

import { useDownload, type DownloadState } from "./downloads";

/** The road network on this computer, which travel times need. */
export type RoadState = DownloadState<{
  day: string;
  size: number;
  /** Whether a register added the daycares that the map lacks. */
  all_daycares: boolean;
}> & { credit: string };

/** What a table of nearest places must say while the map alone tells where the daycares are. */
export const FEW_DAYCARES =
  "The map lacks about half of all daycares. Add a key for the public registers, and download the roads again.";

/** The timetables of public transport, which are part of the road network. */
export type TimetableState = DownloadState<{
  downloaded: string;
  /** The days that the timetables cover. */
  first: string;
  last: string;
  /** The normal weekday that the travel times by public transport use. */
  weekday: string;
}> & {
  /** The timetables build the network again from its roads, so the roads come first. */
  needs_roads: boolean;
  credit: string;
};

/** The road network on this computer. */
export const useRoads = () => useNewNetwork(useDownload<RoadState>("roads"));

/** The timetables on this computer. New ones make a new network. */
export const useTimetables = () => useNewNetwork(useDownload<TimetableState>("roads/timetables"));

/** A new network changes the travel times of all homes, so the page asks for the homes again. */
function useNewNetwork<File extends { state: DownloadState<unknown> | undefined }>(file: File): File {
  const client = useQueryClient();
  const network = file.state && JSON.stringify(file.state.installed);
  const before = useRef(network);
  useEffect(() => {
    if (before.current !== undefined && before.current !== network) {
      void client.invalidateQueries({ queryKey: ["evaluation"] });
      void client.invalidateQueries({ queryKey: ["house"] });
      void client.invalidateQueries({ queryKey: ["roads"] });
    }
    before.current = network;
  }, [client, network]);
  return file;
}
