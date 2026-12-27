import { useEffect, useRef, useState } from "react";

import { useEvaluation, type Catalogue, type Field, type Region, type Search, type Show } from "./api";
import { CollectionBar } from "./CollectionBar";
import { SearchEditor } from "./editor/SearchEditor";
import { HomeCards } from "./HomeCards";
import { HomeTable } from "./HomeTable";
import { MapPanel } from "./map/MapPanel";
import { useShortcuts } from "./shortcuts";
import { NewsBar } from "./NewsBar";
import { moveTo, ROWS, TOP, type ListPlace } from "./place";
import { SortChoice } from "./SortChoice";
import { sumUp } from "./summary";
import { useDebounced } from "./useDebounced";
import { useView } from "./view";

interface Props {
  id: number;
  search: Search;
  fields: Map<string, Field>;
  catalogue: Catalogue;
  isEditing: boolean;
  place: ListPlace;
  onPlace: (place: ListPlace) => void;
  onChange: (search: Search) => void;
  onEdit: (isEditing: boolean) => void;
  onCopy: () => void;
  onDelete: () => void;
  onOpen: (home: number) => void;
}

/** One search: its homes on the map or in a table, or the editor with the ranked homes beside it. */
export function SearchPage(props: Props) {
  const { search, fields, place, isEditing, onChange, onEdit, onOpen, onPlace } = props;
  const [view, setView] = useView();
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
  const show = isEditing ? "matches" : place.show;
  const showsHidden = show === "hidden";
  const { data: evaluation, error } = useEvaluation(props.id, useDebounced(search, 60), place.rows, show);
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
            setView("map");
          },
          t: () => {
            setView("table");
          },
        }),
  });

  const count = evaluation?.order.length;
  const setSort = (sort: Search["sort"]) => {
    onChange({ ...search, sort });
  };
  const setShow = (chosen: Show) => {
    onPlace({ ...TOP, show: chosen });
  };
  const heading = (
    <h1 aria-live="polite">
      {count === undefined
        ? "…"
        : `${count} ${showsHidden ? "hidden " : show === "news" ? "new or changed " : ""}${count === 1 ? "home" : "homes"}`}
    </h1>
  );
  const nothing = evaluation && count === 0 && show === "matches" && (
    <p>
      {evaluation.considered === 0
        ? "There are no collected homes in these regions."
        : `The limits hide all ${evaluation.considered} homes in these regions.`}
    </p>
  );
  const more = count !== undefined && count > place.rows && (
    <div>
      <button
        onClick={() => {
          onPlace({ ...place, rows: place.rows + ROWS });
        }}
      >
        Show {Math.min(ROWS, count - place.rows)} more
      </button>
    </div>
  );

  if (isEditing) {
    return (
      <div className="work">
        <SearchEditor {...props} evaluation={evaluation} onDone={() => onEdit(false)} onDraw={startDrawing} />
        <section className="live" aria-label="Homes">
          {heading}
          <CollectionBar id={props.id} search={search} municipalities={props.catalogue.municipalities} />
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
        Edit search
      </button>
      {sumUp(search, fields).map((part) => (
        <span key={part}>{part}</span>
      ))}
    </div>
  );
  const tools = (
    <>
      <div className="row tools">
        {heading}
        {search.wishes.length > 0 && !showsHidden && <ScoreKey />}
        <span className="row" role="group" aria-label="View">
          <button
            aria-pressed={view === "map"}
            onClick={() => {
              setView("map");
            }}
          >
            Map
          </button>
          <button
            aria-pressed={view === "table"}
            onClick={() => {
              setView("table");
            }}
          >
            Table
          </button>
        </span>
        <button
          aria-pressed={showsHidden}
          onClick={() => {
            setShow(showsHidden ? "matches" : "hidden");
          }}
        >
          Show what the limits hide
        </button>
      </div>
      <CollectionBar id={props.id} search={search} municipalities={props.catalogue.municipalities} />
      {evaluation && (
        <NewsBar
          search={props.id}
          evaluation={evaluation}
          fields={fields}
          show={show}
          onShow={setShow}
          onOpen={onOpen}
        />
      )}
      {error && <p role="alert">{error.message}</p>}
      {nothing}
    </>
  );
  if (view === "map" || drawing) {
    return (
      <>
        {summary}
        <main className="map-first">
          <MapPanel
            search={props.id}
            regions={search.regions}
            homeTypes={search.home_types}
            municipalities={props.catalogue.municipalities}
            places={evaluation?.places}
            chosen={place.home}
            pointed={pointed}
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
          <section className="map-side" aria-label="Homes">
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
              />
            )}
            {more}
          </section>
        </main>
      </>
    );
  }
  return (
    <>
      {summary}
      <main>
        {tools}
        {evaluation && evaluation.rows.length > 0 && (
          <HomeTable
            rows={evaluation.rows}
            fields={fields}
            sort={search.sort}
            startAt={place.home}
            onSort={setSort}
            onOpen={onOpen}
          />
        )}
        {more}
      </main>
    </>
  );
}

/** Explains the marks: solid is known, hatched is unknown, dashed is an estimate. */
const ScoreKey = () => (
  <span className="key">
    <span>
      <i className="solid" /> Known
    </span>
    <span>
      <i className="hatched" /> Unknown, could add points
    </span>
    <span className="estimate">Estimate</span>
  </span>
);
