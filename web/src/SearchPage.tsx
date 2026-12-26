import { useEvaluation, type Catalogue, type Field, type Search, type Show } from "./api";
import { CollectionBar } from "./CollectionBar";
import { SearchEditor } from "./editor/SearchEditor";
import { HomeCards } from "./HomeCards";
import { HomeTable } from "./HomeTable";
import { useShortcuts } from "./shortcuts";
import { NewsBar } from "./NewsBar";
import { ROWS, TOP, type ListPlace } from "./place";
import { SortChoice } from "./SortChoice";
import { sumUp } from "./summary";
import { useDebounced } from "./useDebounced";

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

/** One search: its homes in a table, or the editor with the ranked homes beside it. */
export function SearchPage(props: Props) {
  const { search, fields, place, isEditing, onChange, onEdit, onOpen, onPlace } = props;
  const show = isEditing ? "matches" : place.show;
  const showsHidden = show === "hidden";
  const { data: evaluation, error } = useEvaluation(props.id, useDebounced(search, 60), place.rows, show);
  useShortcuts({
    e: () => {
      onEdit(true);
    },
    ...(isEditing && {
      Escape: () => {
        onEdit(false);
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
        <SearchEditor {...props} evaluation={evaluation} onDone={() => onEdit(false)} />
        <section className="live" aria-label="Homes">
          {heading}
          <CollectionBar search={search} municipalities={props.catalogue.municipalities} />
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
  return (
    <>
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
      <main>
        <div className="row tools">
          {heading}
          {search.wishes.length > 0 && !showsHidden && <ScoreKey />}
          <button
            aria-pressed={showsHidden}
            onClick={() => {
              setShow(showsHidden ? "matches" : "hidden");
            }}
          >
            Show what the limits hide
          </button>
        </div>
        <CollectionBar search={search} municipalities={props.catalogue.municipalities} />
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
