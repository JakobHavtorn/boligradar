import { DownloadBar } from "../DownloadBar";
import { formatDate } from "../format";
import { texts } from "../texts";
import type { useMapFile } from "./api";

/** Gets the map file, or a newer one. Nothing else in the page needs it. */
export const MapFileBar = ({ file }: { file: ReturnType<typeof useMapFile> }) => {
  const said = texts().downloads.map;
  return (
    <DownloadBar
      file={file}
      name={said.name}
      about={({ day }) => said.about(formatDate(day))}
      starting={said.starting}
      finishing={said.finishing}
      missing={
        <>
          <b>{said.streetsMissing}</b>
          <p>{said.missing}</p>
        </>
      }
    />
  );
};
