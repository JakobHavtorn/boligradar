import type { ReactNode } from "react";

import type { DownloadState, useDownload } from "./downloads";
import { formatDate, formatSize } from "./format";

interface Props {
  file: ReturnType<typeof useDownload<DownloadState<{ day: string }>>>;
  /** What the file is, such as "map". */
  name: string;
  /** What the user reads while the file is not there. */
  missing: ReactNode;
  /** What happens before the size is known. */
  starting: string;
  /** What happens after the last byte. */
  finishing: string;
}

/** Gets a file for this computer, or a newer one. */
export function DownloadBar({ file, name, missing, starting, finishing }: Props) {
  const { state, error, download, stop } = file;
  if (!state) return error && <p role="alert">{error.message}</p>;
  const { installed, download: running, problem } = state;
  return (
    <div className={installed ? "download" : "download is-missing"}>
      {!installed && !running && missing}
      {running ? (
        <div className="row">
          <progress
            aria-label={`Download of the ${name}`}
            {...(running.total > 0 &&
              running.done < running.total && { max: running.total, value: running.done })}
          />
          <span>{describe(running, starting, finishing)}</span>
          <button onClick={stop}>Stop</button>
        </div>
      ) : (
        <div className="row">
          {installed && (
            <span>
              {capital(name)} of {formatDate(installed.day)}
            </span>
          )}
          <button className={installed ? "link" : "primary"} onClick={download}>
            {installed ? `Download a newer ${name}` : `Download the ${name}`}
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

const capital = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);

function describe(running: { done: number; total: number }, starting: string, finishing: string): string {
  if (running.total === 0) return starting;
  if (running.done >= running.total) return finishing;
  return `${formatSize(running.done)} of ${formatSize(running.total)}`;
}
