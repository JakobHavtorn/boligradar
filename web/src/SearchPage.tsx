import { SlidersHorizontal } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { useEvaluation, type Catalogue, type Field, type Region, type Search, type Show } from "./api";
import { CollectionBar } from "./CollectionBar";
import { Edge } from "./Edge";
import { SearchEditor } from "./editor/SearchEditor";
import { HomeCards } from "./HomeCards";
import { GroupsView } from "./GroupsView";
import { MapPanel } from "./map/MapPanel";
import type { Picks } from "./picks";
import { goTo, type Route } from "./route";
import { ReadingBar } from "./ReadingBar";
import { useShortcuts } from "./shortcuts";
import { moveTo, ROWS, TOP, type ListPlace } from "./place";
import { SortChoice } from "./SortChoice";
import { sumUp } from "./summary";
import { TableView } from "./TableView";
import { useTags } from "./tags";
import { texts } from "./texts";
import { useDebounced } from "./useDebounced";
import { storeView, useView } from "./view";
import { ViewTools, type ShownView } from "./ViewTools";

interface Props {
  id: number;
  search: Search;
  fields: Map<string, Field>;
  catalogue: Catalogue;
  /** The view of this search in the address. */
  route: Extract<Route, { view: "list" | "edit" | "groups" }>;
  picks: Picks;
  place: ListPlace;
  onPlace: (place: ListPlace) => void;
  onChange: (search: Search) => void;
  onEdit: (isEditing: boolean) => void;
  onCopy: () => void;
  onDelete: () => void;
  onOpen: (home: number) => void;
}

/** One search: its homes on the map, in a table or in groups beside each other, or the editor with the ranked homes beside it. */
export function SearchPage(props: Props) {
  const { search, fields, place, route, picks, onChange, onEdit, onOpen, onPlace } = props;
  const isEditing = route.view === "edit";
  const groupBy = route.view === "edit" ? null : (route.groupBy ?? null);
  const homes = route.view === "list" && "homes" in route ? route.homes : undefined;
  // The tag whose homes the page shows, in the address, so that a reload and the back button keep it.
  const mark = route.view === "list" && !("homes" in route) ? (route.mark ?? null) : null;
  const tags = useTags();
  const isMarked = mark !== null;
  const chosenView = useView();
  // The address decides, and only a table has groups below each other.
  const view: ShownView = route.view === "groups" ? "groups" : groupBy ? "table" : chosenView;
  const chooseView = (chosen: ShownView) => {
    if (chosen === view) return;
    if (chosen === "groups") {
      onPlace({ ...place, show: "matches" });
      goTo({ view: "groups", search: props.id, groupBy });
      return;
    }
    storeView(chosen);
    if (view === "groups" || groupBy) goTo({ view: "list", search: props.id });
  };
  const [pointed, setPointed] = useState<number | null>(null);
  const [drawing, setDrawing] = useState<{ at: number | null } | null>(null);
  // Where the editor was when the user left it to draw. It comes back to the same place.
  const editorPlace = useRef<number | null>(null);
  useEffect(() => {
    if (!isEditing || editorPlace.current === null) return;
    window.scrollTo(0, editorPlace.current);
    editorPlace.current = null;
  }, [isEditing]);
  const startDrawing = (at: number | null) => {
    if (isEditing) {
      editorPlace.current = window.scrollY;
      onEdit(false);
    }
    setDrawing({ at });
  };
  const endDrawing = (region: Region | null) => {
    setDrawing(null);
    if (region) {
      const at = drawing?.at ?? search.regions.length;
      onChange({ ...search, regions: search.regions.toSpliced(at, 1, region) });
    }
    if (editorPlace.current !== null) onEdit(true);
  };
  const show = isEditing || view === "groups" || homes || isMarked ? "matches" : place.show;
  const { data: evaluation, error } = useEvaluation(
    props.id,
    useDebounced(search, 60),
    place.rows,
    show,
    homes,
    mark ?? undefined,
  );
  useShortcuts({
    ...(!drawing && {
      e: () => {
        onEdit(true);
      },
      d: () => {
        startDrawing(null);
      },
    }),
    ...(isEditing
      ? {
          Escape: () => {
            onEdit(false);
          },
        }
      : !drawing && {
          m: () => {
            chooseView("map");
          },
          t: () => {
            chooseView("table");
          },
          s: () => {
            chooseView("groups");
          },
        }),
  });

  const count = evaluation?.order.length;
  const setSort = (sort: Search["sort"]) => {
    onChange({ ...search, sort });
  };
  const showAll = () => {
    goTo({ view: "list", search: props.id });
  };
  const setShow = (chosen: Show) => {
    onPlace({ ...TOP, show: chosen });
    if (homes) showAll();
  };
  const setMark = (chosen: number | null) => {
    // The homes of a mark stand on their own, so the choice leaves the groups behind.
    onPlace(TOP);
    goTo({ view: "list", search: props.id, mark: chosen });
  };
  const calculates = evaluation?.calculates;
  const heading = (
    <>
      <h1 aria-live="polite">
        {count === undefined
          ? "…"
          : `${count} ${show === "hidden" ? "hidden " : show === "news" ? "new or changed " : ""}${count === 1 ? "home" : "homes"}`}
      </h1>
      {calculates && (
        <small role="status">
          Calculates distances: {calculates.done} of {calculates.total} homes
        </small>
      )}
    </>
  );
  const lost = homes && count !== undefined ? homes.length - count : 0;
  const choice = homes && (
    <div className="row choice" role="group" aria-label="Homes of an answer">
      <b>
        Only the homes of an answer.
        {lost > 0 &&
          ` ${lost} of the ${homes.length} ${lost === 1 ? "does" : "do"} not match the search now.`}
      </b>
      <button onClick={showAll}>Show all homes</button>
    </div>
  );
  const nothing =
    evaluation && count === 0 && !homes && isMarked ? (
      <p>
        {mark === tags.favourite?.id
          ? texts().marks.noFavourites
          : texts().marks.noTag(tags.all.find((one) => one.id === mark)?.name ?? "")}
      </p>
    ) : (
      evaluation &&
      count === 0 &&
      show === "matches" &&
      !homes && (
        <p>
          {evaluation.considered === 0
            ? "There are no collected homes in these regions."
            : `The limits hide all ${evaluation.considered} homes in these regions.`}
        </p>
      )
    );
  const showMore = () => {
    onPlace({ ...place, rows: place.rows + ROWS });
  };
  const more = count !== undefined && count > place.rows && (
    <div>
      <button onClick={showMore}>Show {Math.min(ROWS, count - place.rows)} more</button>
    </div>
  );

  if (isEditing) {
    return (
      <div className="work">
        <SearchEditor {...props} evaluation={evaluation} onDone={() => onEdit(false)} onDraw={startDrawing} />
        <section className="live" aria-label="Homes">
          {heading}
          <CollectionBar id={props.id} search={search} municipalities={props.catalogue.municipalities} />
          <ReadingBar id={props.id} search={search} onChange={onChange} />
          {error && <p role="alert">{error.message}</p>}
          <SortChoice
            fields={fields}
            sort={search.sort}
            hasScores={search.wishes.length > 0}
            onSort={setSort}
          />
          {nothing}
          {evaluation && <HomeCards rows={evaluation.rows} fields={fields} onOpen={onOpen} />}
          {more}
        </section>
      </div>
    );
  }
  const summary = (
    <div className="summary">
      <button
        onClick={() => {
          onEdit(true);
        }}
      >
        <SlidersHorizontal /> Edit search
      </button>
      {choice}
      {sumUp(search, fields).map((part) => (
        <span key={part}>{part}</span>
      ))}
    </div>
  );
  const tools = (
    <>
      <ViewTools
        id={props.id}
        search={search}
        municipalities={props.catalogue.municipalities}
        fields={fields}
        evaluation={evaluation}
        error={error}
        heading={heading}
        view={drawing ? "map" : view}
        show={show}
        mark={mark}
        onView={chooseView}
        onShow={setShow}
        onMark={setMark}
        onOpen={onOpen}
      />
      <ReadingBar id={props.id} search={search} onChange={onChange} />
      {nothing}
    </>
  );
  if (view === "map" || drawing) {
    return (
      <>
        {summary}
        <main className="map-first">
          <section className="map-side" id="homes" aria-label="Homes">
            {tools}
            <SortChoice
              fields={fields}
              sort={search.sort}
              hasScores={search.wishes.length > 0}
              onSort={setSort}
            />
            {evaluation && (
              <HomeCards
                rows={evaluation.rows}
                fields={fields}
                onOpen={onOpen}
                chosen={place.home}
                onChoose={(home) => {
                  onPlace({ ...place, home });
                }}
                onPoint={setPointed}
                picks={picks}
              />
            )}
            {more}
          </section>
          <Edge
            name="homes"
            label="Width of the homes"
            of="homes"
            side="right"
            least={280}
            normal={340}
            most={720}
          />
          <MapPanel
            search={props.id}
            regions={search.regions}
            homeTypes={search.home_types}
            municipalities={props.catalogue.municipalities}
            places={evaluation?.places}
            only={homes}
            chosen={place.home}
            pointed={pointed}
            picks={picks}
            onChoose={(home) => {
              onPlace(moveTo(place, home, evaluation?.order.indexOf(home) ?? 0));
            }}
            onOpen={onOpen}
            drawing={drawing}
            onDraw={() => {
              startDrawing(null);
            }}
            onDrawn={endDrawing}
          />
        </main>
      </>
    );
  }
  return (
    <>
      {summary}
      <main>
        {tools}
        {view === "groups" ? (
          evaluation &&
          evaluation.considered > 0 && (
            <GroupsView
              id={props.id}
              search={search}
              fields={fields}
              groupBy={groupBy}
              startAt={place.home}
              picks={picks}
              onGroupBy={(chosen) => {
                goTo({ view: "groups", search: props.id, groupBy: chosen }, { replaces: true });
              }}
              onOpen={onOpen}
              onShowAll={(chosen, only) => {
                onPlace(TOP);
                goTo({ view: "list", search: props.id, groupBy: chosen, only });
              }}
            />
          )
        ) : (
          <>
            <SortChoice
              fields={fields}
              sort={search.sort}
              hasScores={search.wishes.length > 0}
              onSort={setSort}
            />
            <TableView
              id={props.id}
              search={search}
              evaluation={evaluation}
              fields={fields}
              place={place}
              groupBy={groupBy}
              only={route.view === "list" ? (route.only ?? null) : null}
              picks={picks}
              onGroupBy={(chosen, only) => {
                // Without a group in the address, the last chosen view shows.
                storeView("table");
                goTo({ view: "list", search: props.id, groupBy: chosen, only });
              }}
              onSort={setSort}
              onOpen={onOpen}
              onMore={showMore}
            />
            {!groupBy && more}
          </>
        )}
      </main>
    </>
  );
}
