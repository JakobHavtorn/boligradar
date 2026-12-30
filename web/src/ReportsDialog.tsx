import { useState } from "react";

import { Dialog } from "./Dialog";
import { formatDate } from "./format";
import {
  useReportChanges,
  useReportFolder,
  useWaitingReports,
  type HomeChoice,
  type WaitingFile,
} from "./reports";

const KINDS = [
  { kind: "condition", name: "Condition report (tilstandsrapport)" },
  { kind: "electrical", name: "Electrical report (elinstallationsrapport)" },
];

/** The folder that Boligradar watches for reports, and the files in it that wait for a home. */
export function ReportsDialog({ onClose }: { onClose: () => void }) {
  const { data: folder } = useReportFolder();
  const { data: waiting, error } = useWaitingReports();
  return (
    <Dialog onClose={onClose} aria-labelledby="reports-title" className="reports">
      <h2 id="reports-title">Reports</h2>
      <p>
        Save the reports that the estate agent sends you in one folder. Boligradar reads page 1 of each new
        PDF file there, with code and on this computer, and suggests the home. It never changes or deletes a
        file in the folder. No file goes to a model before you add it to a home.
      </p>
      <FolderForm path={folder?.path ?? null} />
      {error && <p role="alert">{error.message}</p>}
      {waiting?.problem && <p role="alert">{waiting.problem}</p>}
      {folder?.path && waiting?.files.length === 0 && !waiting.problem && <p>No new report waits.</p>}
      {waiting?.files.map((file) => (
        <WaitingReport key={file.id} file={file} homes={waiting.homes} />
      ))}
      <form method="dialog">
        <button>Close</button>
      </form>
    </Dialog>
  );
}

function FolderForm({ path }: { path: string | null }) {
  const { watch } = useReportChanges();
  const [typed, setTyped] = useState(path ?? "");
  return (
    <form
      className="row"
      onSubmit={(event) => {
        event.preventDefault();
        watch.mutate(typed.trim() || null);
      }}
    >
      <label>
        Folder to watch{" "}
        <input
          value={typed}
          placeholder="~/Downloads/Reports"
          onChange={(event) => {
            setTyped(event.target.value);
          }}
        />
      </label>
      <button disabled={watch.isPending}>{path ? "Change" : "Watch"}</button>
      {path && (
        <button
          type="button"
          onClick={() => {
            setTyped("");
            watch.mutate(null);
          }}
        >
          Stop watching
        </button>
      )}
      {!path && <small>Off until you choose a folder.</small>}
      {watch.error && <span role="alert">{watch.error.message}</span>}
    </form>
  );
}

const addressOf = ({ street, postcode }: HomeChoice) => `${street}, ${postcode}`;

function WaitingReport({ file, homes }: { file: WaitingFile; homes: HomeChoice[] }) {
  const { confirm, ignore } = useReportChanges();
  const { suggestion } = file;
  const suggested = suggestion.homes.map((id) => homes.find((one) => one.id === id)).filter((one) => !!one);
  const others = homes.filter((one) => !suggestion.homes.includes(one.id));
  const [home, setHome] = useState(suggested[0]?.id ?? null);
  const [kind, setKind] = useState<string>(suggestion.kind ?? "condition");
  const [part, setPart] = useState("home");
  const chosen = homes.find((one) => one.id === home);
  const period = suggestion.period_start
    ? `Valid from ${formatDate(suggestion.period_start)}${suggestion.period_end ? ` to ${formatDate(suggestion.period_end)}` : ""}.`
    : "Page 1 states no period that code can read.";
  return (
    <article className="waiting-report" aria-label={file.name}>
      <h3>{file.name}</h3>
      {suggestion.problem ? (
        <p className="unknown">Code cannot read this file: {suggestion.problem}</p>
      ) : (
        <p>
          {suggested.length > 0
            ? `Page 1 names ${suggested.map(addressOf).join(" and ")}.`
            : "Page 1 names no home of your searches. Choose one, or ignore the file."}{" "}
          {period}
        </p>
      )}
      <p className="row">
        <select
          aria-label={`Home for ${file.name}`}
          value={home ?? ""}
          onChange={(event) => {
            setHome(event.target.value ? Number(event.target.value) : null);
          }}
        >
          <option value="">Choose a home</option>
          {suggested.length > 0 && (
            <optgroup label="Named on page 1">
              {suggested.map((one) => (
                <option key={one.id} value={one.id}>
                  {addressOf(one)}
                </option>
              ))}
            </optgroup>
          )}
          <optgroup label="All homes of your searches">
            {others.map((one) => (
              <option key={one.id} value={one.id}>
                {addressOf(one)}
              </option>
            ))}
          </optgroup>
        </select>
        <select
          aria-label={`Kind of ${file.name}`}
          value={kind}
          onChange={(event) => {
            setKind(event.target.value);
          }}
        >
          {KINDS.map((one) => (
            <option key={one.kind} value={one.kind}>
              {one.name}
            </option>
          ))}
        </select>
        {chosen?.is_apartment && (
          <select
            aria-label={`What ${file.name} is about`}
            value={part}
            onChange={(event) => {
              setPart(event.target.value);
            }}
          >
            <option value="home">The apartment</option>
            <option value="common">The common property (fællesarealer)</option>
          </select>
        )}
      </p>
      <p className="row">
        <button
          disabled={home === null || confirm.isPending}
          onClick={() => {
            if (home !== null)
              confirm.mutate({ id: file.id, home_id: home, kind, part: chosen?.is_apartment ? part : null });
          }}
        >
          Add to the home
        </button>
        <button
          onClick={() => {
            ignore.mutate(file.id);
          }}
        >
          Ignore it
        </button>
      </p>
      {(confirm.error ?? ignore.error) && <p role="alert">{(confirm.error ?? ignore.error)?.message}</p>}
    </article>
  );
}
