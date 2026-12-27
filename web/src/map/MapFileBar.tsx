import { formatDate, formatNumber } from "../format";
import type { useMapFile } from "./api";

const megabytes = (bytes: number) => `${formatNumber(Math.round(bytes / 1e6))} MB`;

/** Gets the map file, or a newer one. Nothing else in the page needs it. */
export function MapFileBar({ file }: { file: ReturnType<typeof useMapFile> }) {
  const { state, error, download, stop } = file;
  if (!state) return error && <p role="alert">{error.message}</p>;
  const { installed, download: running, problem } = state;
  return (
    <div className={installed ? "map-file" : "map-file is-missing"}>
      {!installed && !running && (
        <>
          <b>The streets are missing</b>
          <p>
            Download the map of Denmark, about 625 MB, to this computer. After that, nobody can see where you
            look. The map provider only sees that you download Denmark.
          </p>
        </>
      )}
      {running ? (
        <div className="row">
          <progress
            aria-label="Download of the map"
            {...(running.total > 0 && { max: running.total, value: running.done })}
          />
          <span>
            {running.total > 0
              ? `${megabytes(running.done)} of ${megabytes(running.total)}`
              : "Finds the parts with Denmark"}
          </span>
          <button onClick={stop}>Stop</button>
        </div>
      ) : (
        <div className="row">
          {installed && <span>Map of {formatDate(installed.day)}</span>}
          <button className={installed ? "link" : "primary"} onClick={download}>
            {installed ? "Download a newer map" : "Download the map"}
          </button>
        </div>
      )}
      {[problem, error?.message].map(
        (text) =>
          text && (
            <p role="alert" key={text}>
              {text}
            </p>
          ),
      )}
    </div>
  );
}
