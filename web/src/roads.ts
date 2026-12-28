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

/** A new network changes the distances of all homes, so the page asks for the homes again. */
export function useRoads() {
  const client = useQueryClient();
  const file = useDownload<RoadState>("roads");
  const network = file.state && JSON.stringify(file.state.installed);
  const before = useRef(network);
  useEffect(() => {
    if (before.current !== undefined && before.current !== network) {
      void client.invalidateQueries({ queryKey: ["evaluation"] });
      void client.invalidateQueries({ queryKey: ["house"] });
    }
    before.current = network;
  }, [client, network]);
  return file;
}
