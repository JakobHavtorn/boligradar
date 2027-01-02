import { useId, useState } from "react";

import type { Sentence } from "./server";
import { Sheet } from "./Dialog";
import { formatDate } from "./format";
import {
  useReportChanges,
  useReportFolder,
  useWaitingReports,
  type HomeChoice,
  type WaitingFile,
} from "./reports";
import { texts, write } from "./texts";

/** The folder that Boligradar watches for reports, and the files in it that wait for a home. */
export function ReportsDialog({ onClose }: { onClose: () => void }) {
  const { data: folder } = useReportFolder();
  const { data: waiting, error } = useWaitingReports();
  const said = texts().windows.reports;
  return (
    <Sheet title={said.title} intro={said.intro} className="reports" onClose={onClose}>
      {error && <p role="alert">{error.message}</p>}
      {waiting?.problem && <p role="alert">{waiting.problem}</p>}
      <FolderForm
        path={folder?.path ?? null}
        canChoose={folder?.can_choose ?? false}
        note={folder?.note ?? null}
      />
      {folder?.path && waiting?.files.length === 0 && !waiting.problem && (
        <p className="intro">{said.none}</p>
      )}
      {waiting?.files.map((file) => (
        <WaitingReport key={file.id} file={file} homes={waiting.homes} />
      ))}
    </Sheet>
  );
}

function FolderForm({
  path,
  canChoose,
  note,
}: {
  path: string | null;
  canChoose: boolean;
  note: Sentence | null;
}) {
  const { watch, choose } = useReportChanges();
  const said = texts().windows.reports;
  const [typed, setTyped] = useState<string | null>(null);
  const folder = typed ?? path ?? said.placeholder;
  const setFolder = (chosen: string) => {
    setTyped(chosen);
  };
  const title = useId();
  return (
    <section aria-labelledby={title}>
      <h3 id={title}>{said.folder}</h3>
      <form
        className="rows"
        onSubmit={(event) => {
          event.preventDefault();
          watch.mutate(folder.trim() || null);
        }}
      >
        <input
          aria-label={said.folder}
          value={folder}
          placeholder={said.placeholder}
          onChange={(event) => {
            setFolder(event.target.value);
          }}
        />
        <div className="row">
          {canChoose && (
            <button
              type="button"
              disabled={choose.isPending}
              onClick={() => {
                choose.mutate(undefined, {
                  onSuccess: (chosen) => {
                    if (chosen.path) setFolder(chosen.path);
                  },
                });
              }}
            >
              {choose.isPending ? said.choosing : said.select}
            </button>
          )}
          <button disabled={watch.isPending}>{path ? said.change : said.watch}</button>
          {path && (
            <button
              type="button"
              onClick={() => {
                setTyped(null);
                watch.mutate(null);
              }}
            >
              {said.stopWatch}
            </button>
          )}
        </div>
      </form>
      <small>{said.note}</small>
      {!path && <small>{said.off}</small>}
      {watch.error && <p role="alert">{watch.error.message}</p>}
      {choose.error && <p role="alert">{choose.error.message}</p>}
      {note && <p role="status">{write(note)}</p>}
    </section>
  );
}

const addressOf = ({ street, postcode }: HomeChoice) => `${street}, ${postcode}`;

function WaitingReport({ file, homes }: { file: WaitingFile; homes: HomeChoice[] }) {
  const { confirm, ignore } = useReportChanges();
  const { suggestion } = file;
  const said = texts().windows.reports;
  const kinds = Object.entries(said.kinds) as [kind: string, name: string][];
  const suggested = suggestion.homes.map((id) => homes.find((one) => one.id === id)).filter((one) => !!one);
  const others = homes.filter((one) => !suggestion.homes.includes(one.id));
  const [home, setHome] = useState(suggested[0]?.id ?? null);
  const [kind, setKind] = useState<string>(suggestion.kind ?? "condition");
  const [part, setPart] = useState("home");
  const chosen = homes.find((one) => one.id === home);
  const period = suggestion.period_start
    ? said.valid(
        formatDate(suggestion.period_start),
        suggestion.period_end ? formatDate(suggestion.period_end) : null,
      )
    : said.noPeriod;
  return (
    <article className="waiting-report" aria-label={file.name}>
      <h3>{file.name}</h3>
      {suggestion.problem ? (
        <p className="unknown">{said.cannot(write(suggestion.problem))}</p>
      ) : (
        <p>
          {suggested.length > 0 ? said.names(suggested.map(addressOf).join(" and ")) : said.namesNone}{" "}
          {period}
        </p>
      )}
      <p className="row">
        <select
          aria-label={said.homeOf(file.name)}
          value={home ?? ""}
          onChange={(event) => {
            setHome(event.target.value ? Number(event.target.value) : null);
          }}
        >
          <option value="">{said.chooseHome}</option>
          {suggested.length > 0 && (
            <optgroup label={said.namedOnPage}>
              {suggested.map((one) => (
                <option key={one.id} value={one.id}>
                  {addressOf(one)}
                </option>
              ))}
            </optgroup>
          )}
          <optgroup label={said.allHomes}>
            {others.map((one) => (
              <option key={one.id} value={one.id}>
                {addressOf(one)}
              </option>
            ))}
          </optgroup>
        </select>
        <select
          aria-label={said.kindOf(file.name)}
          value={kind}
          onChange={(event) => {
            setKind(event.target.value);
          }}
        >
          {kinds.map(([one, name]) => (
            <option key={one} value={one}>
              {name}
            </option>
          ))}
        </select>
        {chosen?.is_apartment && (
          <select
            aria-label={said.whatOf(file.name)}
            value={part}
            onChange={(event) => {
              setPart(event.target.value);
            }}
          >
            <option value="home">{said.apartment}</option>
            <option value="common">{said.common}</option>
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
          {said.addTo}
        </button>
        <button
          onClick={() => {
            ignore.mutate(file.id);
          }}
        >
          {said.ignore}
        </button>
      </p>
      {(confirm.error ?? ignore.error) && <p role="alert">{(confirm.error ?? ignore.error)?.message}</p>}
    </article>
  );
}
