import { DownloadBar } from "../DownloadBar";
import { formatDate } from "../format";
import type { useMapFile } from "./api";

/** Gets the map file, or a newer one. Nothing else in the page needs it. */
export const MapFileBar = ({ file }: { file: ReturnType<typeof useMapFile> }) => (
  <DownloadBar
    file={file}
    name="map"
    about={({ day }) => `Map of ${formatDate(day)}`}
    starting="Finds the parts with Denmark"
    finishing="Stores the map"
    missing={
      <>
        <b>The streets are missing</b>
        <p>
          Download the map of Denmark to this computer, about 625 MB. After that, it works without the
          internet.
        </p>
      </>
    }
  />
);
