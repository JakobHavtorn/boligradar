import { useDownload, type DownloadState } from "./downloads";

/** The road network on this computer, which travel times need. */
export type RoadState = DownloadState<{ day: string; size: number }> & { credit: string };

export const useRoads = () => useDownload<RoadState>("roads");
