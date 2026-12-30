import { RefreshCw } from "lucide-react";

import type { Search } from "./api";
import { areasOf, useCollection, type Area, type AreaState, type Collection } from "./collection";
import { Coverage } from "./Coverage";
import { formatMoment, sourceName } from "./format";
import { LongList } from "./LongList";
import { useKeys } from "./keys";
import { PlanProgress } from "./LocalPlans";
import { useShortcuts } from "./shortcuts";

interface Props {
  id: number;
  search: Search;
  municipalities: Record<string, string>;
}

/** Where the homes come from and how old they are, with the button to collect again. */
export function CollectionBar({ id, search, municipalities }: Props) {
  const { state, start, error } = useCollection();
  const { data: keys } = useKeys();
  // The notice about the key says the same, with the way to solve it.
  const key = keys?.find((one) => one.id === "datafordeler");
  const isKeyFault = key?.state === "refused" || key?.state === "missing";
  // The homes are complete when their places are checked. A new collection interrupts those questions.
  const isCollecting = state?.is_running === true && state.checking === null;
  const canStart = state !== undefined && !isCollecting;
  useShortcuts({
    c: () => {
      if (canStart) start();
    },
  });
  if (!state) return error && <p role="alert">{error.message}</p>;

  const nameOf = ({ kind, code }: Area) => (kind === "postcode" ? code : (municipalities[code] ?? code));
  const areas = areasOf(search, state.areas);
  const notes = byMessage(areas);
  const failed = notes.filter((note) => note.failed).length;
  return (
    <div className="collection">
      <div className="row">
        <span>
          Homes from{" "}
          {state.sources.map(sourceName).join(" and ") || "no source, because all are off in the settings"}
          {isCollecting ? "" : `, ${age(areas.map((one) => one.last_complete))}`}
        </span>
        {isCollecting ? (
          <Running state={state} nameOf={nameOf} />
        ) : (
          <button
            onClick={() => {
              start();
            }}
          >
            <RefreshCw /> Collect now
          </button>
        )}
      </div>
      {[state.problem, error?.message].map(
        (text) =>
          text && (
            <p role="alert" key={text}>
              {text}
            </p>
          ),
      )}
      <details className="source-notes">
        <summary>
          Notes on the sources
          {failed > 0 && <span className="doubt">, {failed === 1 ? "1 problem" : `${failed} problems`}</span>}
        </summary>
        {state.checking && (
          <p role="status">
            Checks plans and risks around the homes: {state.checking.done} of {state.checking.all}
          </p>
        )}
        <PlanProgress />
        <Coverage search={id} />
        {notes.map(({ source, message, failed: hasFailed, areas: same }) => (
          <div role={hasFailed ? "alert" : "status"} key={`${source} ${message}`}>
            {sourceName(source)}
            {same.length === 1 ? (
              `, ${same.map(nameOf).join()}: ${message}`
            ) : (
              <>
                : {message}. This holds for <LongList names={same.map(nameOf)} many="regions" />
              </>
            )}
          </div>
        ))}
        {state.register_problem && !state.is_running && !isKeyFault && (
          <p role="status">{state.register_problem}</p>
        )}
      </details>
    </div>
  );
}

/** One entry for each message of a source, with all the areas that have it. */
function byMessage(states: AreaState[]) {
  const found = new Map<string, { source: string; message: string; failed: boolean; areas: Area[] }>();
  for (const { source, area, message, failed } of states) {
    if (message === null) continue;
    const key = `${source} ${String(failed)} ${message}`;
    const same = found.get(key) ?? { source, message, failed, areas: [] };
    same.areas.push(area);
    found.set(key, same);
  }
  return [...found.values()];
}

function Running({ state, nameOf }: { state: Collection; nameOf: (area: Area) => string }) {
  const { activity, waiting } = state;
  if (!activity) return <span>Starts to collect</span>;
  const { pages, pages_read: read, found } = activity;
  return (
    <>
      <progress
        aria-label="Collection"
        {...(pages === null ? {} : { max: Math.max(1, pages), value: pages === 0 ? 1 : read })}
      />
      <span>
        {sourceName(activity.source)}, {nameOf(activity.area)}: {found} homes
        {pages !== null && pages > 0 && `, ${read} of ${pages} pages`}
        {waiting > 0 && `. Then ${waiting} more ${waiting === 1 ? "region" : "regions"}`}
      </span>
    </>
  );
}

/** The age of the oldest part, so that the text never promises too much. */
function age(moments: (string | null)[]): string {
  if (moments.length === 0) return "no region yet";
  const known = moments.filter((moment) => moment !== null).sort();
  const missing = moments.length - known.length;
  if (known[0] === undefined) return "not collected yet";
  return `collected ${formatMoment(known[0])}${missing > 0 ? `, ${missing} not collected yet` : ""}`;
}
