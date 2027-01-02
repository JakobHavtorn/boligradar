import { RefreshCw } from "lucide-react";

import type { Search } from "./api";
import { areasOf, useCollection, type Area, type AreaState, type Collection } from "./collection";
import { Coverage } from "./Coverage";
import { formatList, formatMoment, sourceName } from "./format";
import { LongList } from "./LongList";
import { useKeys } from "./keys";
import { PlanProgress } from "./LocalPlans";
import { Said, Sentences } from "./Said";
import { useShortcuts } from "./shortcuts";
import { texts } from "./texts";
import type { Sentence } from "./server";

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
  const said = texts().list.collection;
  return (
    <div className="collection">
      <div className="row">
        <span>
          {said.from} {formatList(state.sources.map(sourceName)) || said.noSource}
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
            <RefreshCw /> {said.now}
          </button>
        )}
      </div>
      {state.problem && (
        <p role="alert">
          <Said sentence={state.problem} />
        </p>
      )}
      {error && <p role="alert">{error.message}</p>}
      <details className="source-notes">
        <summary>
          {said.notes}
          {failed > 0 && <span className="doubt">{said.problems(failed)}</span>}
        </summary>
        {state.checking && <p role="status">{said.checks(state.checking.done, state.checking.all)}</p>}
        <PlanProgress />
        <Coverage search={id} />
        {notes.map(({ source, messages, failed: hasFailed, areas: same }) => (
          <div role={hasFailed ? "alert" : "status"} key={`${source} ${JSON.stringify(messages)}`}>
            {sourceName(source)}
            {same.length === 1 ? (
              <>
                {", "}
                {same.map(nameOf).join()}: <Sentences list={messages} />
              </>
            ) : (
              <>
                : <Sentences list={messages} />. {said.holdsFor}{" "}
                <LongList names={same.map(nameOf)} many={said.regionsWord} />
              </>
            )}
          </div>
        ))}
        {state.register_problem && !state.is_running && !isKeyFault && (
          <p role="status">
            <Said sentence={state.register_problem} />
          </p>
        )}
      </details>
    </div>
  );
}

/** One entry for each message of a source, with all the areas that have it. */
function byMessage(states: AreaState[]) {
  const found = new Map<string, { source: string; messages: Sentence[]; failed: boolean; areas: Area[] }>();
  for (const { source, area, message, failed } of states) {
    if (message.length === 0) continue;
    const key = `${source} ${String(failed)} ${JSON.stringify(message)}`;
    const same = found.get(key) ?? { source, messages: message, failed, areas: [] };
    same.areas.push(area);
    found.set(key, same);
  }
  return [...found.values()];
}

function Running({ state, nameOf }: { state: Collection; nameOf: (area: Area) => string }) {
  const { activity, waiting } = state;
  const said = texts().list.collection;
  if (!activity) return <span>{said.starts}</span>;
  const { pages, pages_read: read, found } = activity;
  return (
    <>
      <progress
        aria-label={said.progress}
        {...(pages === null ? {} : { max: Math.max(1, pages), value: pages === 0 ? 1 : read })}
      />
      <span>
        {sourceName(activity.source)}, {nameOf(activity.area)}: {said.homes(found)}
        {pages !== null && pages > 0 && `, ${said.pages(read, pages)}`}
        {waiting > 0 && said.thenMore(waiting)}
      </span>
    </>
  );
}

/** The age of the oldest part, so that the text never promises too much. */
function age(moments: (string | null)[]): string {
  const said = texts().list.collection;
  if (moments.length === 0) return said.noRegion;
  const known = moments.filter((moment) => moment !== null).sort();
  const missing = moments.length - known.length;
  if (known[0] === undefined) return said.notCollected;
  return `${said.collected(formatMoment(known[0]))}${missing > 0 ? said.missing(missing) : ""}`;
}
