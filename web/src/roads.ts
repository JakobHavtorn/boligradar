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

export const useRoads = () => useDownload<RoadState>("roads");
