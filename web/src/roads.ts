import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef } from "react";

import { useDownload, type DownloadState } from "./downloads";

/** The road network on this computer, which travel times need. */
export type RoadState = DownloadState<{ day: string; size: number }> & { credit: string };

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
