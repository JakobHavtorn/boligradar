import type { ReactNode } from "react";

import type { DownloadState, useDownload } from "./downloads";
import { formatSize } from "./format";
import { texts } from "./texts";

interface Props<Installed> {
  file: ReturnType<typeof useDownload<DownloadState<Installed>>>;
  /** What the file is, such as "map". */
  name: string;
  /** What the user reads about the file that is there, such as its date. */
  about: (installed: Installed) => string;
  /** Why the download cannot start yet. */
  blocked?: string | null;
  /** What the user reads while the file is not there. */
  missing: ReactNode;
  /** What happens before the size is known. */
  starting: string;
  /** What happens after the last byte. */
  finishing: string;
}

/** Gets a file for this computer, or a newer one. */
export function DownloadBar<Installed>({
  file,
  name,
  about,
  blocked = null,
  missing,
  starting,
  finishing,
}: Props<Installed>) {
  const { state, error, download, stop } = file;
  const said = texts().downloads;
  if (!state) return error && <p role="alert">{error.message}</p>;
  const { installed, download: running, problem } = state;
  return (
    <div className={installed ? "download" : "download is-missing"}>
      {!installed && !running && missing}
      {running ? (
        <div className="row">
          <progress
            aria-label={said.of(name)}
            {...(running.total > 0 &&
              running.done < running.total && { max: running.total, value: running.done })}
          />
          <span>{describe(running, starting, finishing)}</span>
          <button onClick={stop}>{said.stop}</button>
        </div>
      ) : (
        <div className="row">
          {installed && <span>{about(installed)}</span>}
          <button
            className={installed ? "link" : "primary"}
            disabled={blocked !== null}
            title={blocked ?? undefined}
            onClick={download}
          >
            {installed ? said.newest(name) : said.get(name)}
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

function describe(running: { done: number; total: number }, starting: string, finishing: string): string {
  if (running.total === 0) return starting;
  if (running.done >= running.total) return finishing;
  return `${formatSize(running.done)} of ${formatSize(running.total)}`;
}
