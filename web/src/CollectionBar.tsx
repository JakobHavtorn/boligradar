import { RefreshCw } from "lucide-react";
import type { ReactNode } from "react";

import type { Search } from "./api";
import {
  areasOf,
  useCollection,
  useCoverage,
  type Area,
  type AreaState,
  type Collection,
} from "./collection";
import { Coverage } from "./Coverage";
import { formatList, formatMoment, sourceName } from "./format";
import { useKeys } from "./keys";
import { PlanProgress, useLocalPlans } from "./LocalPlans";
import { LongList } from "./LongList";
import { Said, Sentences } from "./Said";
import { useShortcuts } from "./shortcuts";
import type { Sentence, WarningKind } from "./server";
import { texts, write } from "./texts";

interface Props {
  id: number;
  search: Search;
  municipalities: Record<string, string>;
}

/** Where the homes come from and how old they are, with the notes of the sources and the button to collect again. */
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
  const said = texts().list.collection;
  return (
    <div className="collection">
      <div className="row">
        <span>
          {said.from} {formatList(state.sources.map(sourceName)) || said.noSource}
          {isCollecting ? "" : `, ${age(areas.map((one) => one.last_complete))}`}
        </span>
        {state.checking && (
          <small role="status">{said.checks(state.checking.done, state.checking.all)}</small>
        )}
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
      {error && <p role="alert">{error.message}</p>}
      <Notes id={id} state={state} areas={areas} nameOf={nameOf} isKeyFault={isKeyFault} />
    </div>
  );
}

/** One kind of note over the results. `summary` is the line; `details` opens from it by a click or a key. */
interface Note {
  kind: WarningKind | "problem" | "incomplete" | "register" | "coverage" | "raw" | "more";
  /** Whether the user must act. Those lines stand out; the others only inform. */
  act: boolean;
  summary: ReactNode;
  details?: ReactNode;
  /** What sets this note apart from the others of the same kind. */
  id: string;
}

interface NotesProps {
  id: number;
  state: Collection;
  areas: AreaState[];
  nameOf: (area: Area) => string;
  isKeyFault: boolean;
}

/** The kinds of warnings, in the order that their lines take: the ones that need action first. */
const KINDS: [WarningKind, boolean][] = [
  ["changed_page", true],
  ["site_down", true],
  ["unread_list", true],
  ["fewer_homes", true],
  ["no_page", false],
];

/** The notes over the results: one line per kind, and the details one click away, never more lines than fit. */
function Notes({ id, state, areas, nameOf, isKeyFault }: NotesProps) {
  const said = texts().list.notes;
  const { data: regions = [] } = useCoverage(id);
  const covered = regions.filter(({ indexes }) => indexes.length > 1);
  const plans = usePlansSaySomething();

  const notes: Note[] = [];
  if (state.problem)
    notes.push({ kind: "problem", act: true, summary: <Said sentence={state.problem} />, id: "problem" });
  const failed = areas.filter((one) => one.failed);
  if (failed.length > 0)
    notes.push({
      kind: "incomplete",
      act: true,
      summary: said.incomplete(failed.length),
      details: failed.map((one) => (
        <p key={`${one.source} ${String(one.area)}`}>
          {sourceName(one.source)}, {nameOf(one.area)}: <Sentences list={one.message} />
        </p>
      )),
      id: "incomplete",
    });
  for (const [kind, act] of KINDS) {
    const sites = sitesOf(kind, areas);
    if (sites.length === 0) continue;
    const homes = new Set(sites.flatMap(({ entries }) => entries.flatMap((one) => one.homes)));
    const names = sites.map(({ site }) => sourceName(site));
    const [only] = names;
    const named = names.length === 1 && only !== undefined ? only : said.severalSites(names.length);
    if (kind === "no_page")
      notes.push({
        kind,
        act,
        summary: said.noPage(homes.size),
        details: <Sites sites={sites} />,
        id: kind,
      });
    else if (kind === "changed_page")
      notes.push({
        kind,
        act,
        summary: said.changedPage(homes.size),
        details: <Sites sites={sites} />,
        id: kind,
      });
    else if (kind === "site_down")
      notes.push({ kind, act, summary: said.siteDown(named), details: <Sites sites={sites} />, id: kind });
    else if (kind === "fewer_homes")
      notes.push({ kind, act, summary: said.fewer(named), details: <Sites sites={sites} />, id: kind });
    else notes.push({ kind, act, summary: said.unread, details: <Sites sites={sites} />, id: kind });
  }
  if (state.register_problem && !state.is_running && !isKeyFault)
    notes.push({
      kind: "register",
      act: true,
      summary: <Said sentence={state.register_problem} />,
      id: "register",
    });
  if (covered.length > 0)
    notes.push({
      kind: "coverage",
      act: false,
      summary: said.coverage(covered.length),
      details: <Coverage search={id} />,
      id: "coverage",
    });
  // A run from before the warnings kept their kind stored finished sentences; each group of them
  // shows as its own line, in the language that each of its sentences was written in.
  const old = new Map<string, { messages: Sentence[]; areas: Area[] }>();
  for (const one of areas) {
    if (one.failed || one.message.length === 0) continue;
    const key = JSON.stringify(one.message);
    const same = old.get(key) ?? { messages: one.message, areas: [] };
    same.areas.push(one.area);
    old.set(key, same);
  }
  for (const [key, { messages, areas: same }] of old)
    notes.push({
      kind: "raw",
      act: false,
      summary: <Sentences list={messages} />,
      details: (
        <p>
          {said.holdsFor} <LongList names={same.map(nameOf)} many={said.regionsWord} />
        </p>
      ),
      id: `raw ${key}`,
    });

  // At most three lines of status, whatever the number of postcodes: the row of the collection, the
  // plans, and what remains of the kinds. Kinds that get no line join one line with all of them in it.
  const slots = plans ? 1 : 2;
  const lines =
    notes.length <= slots
      ? notes
      : [
          ...notes.slice(0, slots - 1),
          {
            kind: "more" as const,
            act: notes.slice(slots - 1).some((one) => one.act),
            summary: said.more(notes.length - slots + 1),
            details: notes.slice(slots - 1).map((note) => (
              <div key={note.id}>
                <p>
                  <b>{note.summary}</b>
                </p>
                {note.details}
              </div>
            )),
            id: "more",
          },
        ];
  return (
    <>
      {plans && <PlanProgress />}
      {lines.map((note) => (
        <NoteLine key={note.id} note={note} />
      ))}
    </>
  );
}

/** One line of a note, with the details in a fold that the keyboard opens too. */
function NoteLine({ note }: { note: Note }) {
  const className = note.act ? "note act" : "note";
  const role = note.act ? "alert" : "status";
  if (!note.details)
    return (
      <p className={className} role={role}>
        {note.summary}
      </p>
    );
  return (
    <details className={className} role={role}>
      <summary>{note.summary}</summary>
      <div className="note-details">{note.details}</div>
    </details>
  );
}

/** One sentence of a warning, with the homes that it names. */
interface Entry {
  sentence: string;
  homes: string[];
}

/** The warnings of one kind, grouped by site, in their order. */
interface SiteEntries {
  site: string;
  entries: Entry[];
}

function sitesOf(kind: WarningKind, areas: AreaState[]): SiteEntries[] {
  const sites = new Map<string, Entry[]>();
  for (const area of areas) {
    for (const warning of area.warnings) {
      if (warning.kind !== kind) continue;
      const entries = sites.get(warning.site) ?? [];
      const entry: Entry = { sentence: write(warning.note), homes: warning.homes };
      // The same warning can come from the run of two indexes; it counts once.
      if (!entries.some((one) => one.sentence === entry.sentence && one.homes.join() === entry.homes.join()))
        entries.push(entry);
      sites.set(warning.site, entries);
    }
  }
  return [...sites].map(([site, entries]) => ({ site, entries }));
}

/** The details of the warnings of one kind: each sentence, and the homes that it names. */
function Sites({ sites }: { sites: SiteEntries[] }) {
  return (
    <>
      {sites.flatMap(({ entries }) =>
        entries.map((entry) => (
          <p key={`${entry.sentence} ${entry.homes.join()}`}>
            {entry.sentence}
            {entry.homes.length > 0 && <span className="note-homes"> {entry.homes.join(" · ")}</span>}
          </p>
        )),
      )}
    </>
  );
}

/** Whether the row of the local plans says anything: it fetches, it waits, or plans failed. */
function usePlansSaySomething(): boolean {
  const { state } = useLocalPlans();
  if (!state?.is_on) return false;
  const isHeld = !state.is_fetching && (state.is_stopped || state.problem !== null) && state.waiting > 0;
  return state.is_fetching || isHeld || state.failed.length > 0;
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
