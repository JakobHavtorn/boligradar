import { Columns3, EyeOff, Map as MapIcon, Table2 } from "lucide-react";
import type { ReactNode } from "react";

import type { Evaluation, Field, Search, Show } from "./api";
import { CollectionBar } from "./CollectionBar";
import { MarkChoice } from "./MarkChoice";
import { NewsBar } from "./NewsBar";
import type { View } from "./view";

export type ShownView = View | "groups";

const VIEWS: [ShownView, string, ReactNode][] = [
  ["map", "Map", <MapIcon key="map" />],
  ["table", "Table", <Table2 key="table" />],
  ["groups", "Compare", <Columns3 key="groups" />],
];

interface Props {
  id: number;
  search: Search;
  municipalities: Record<string, string>;
  fields: Map<string, Field>;
  evaluation: Evaluation | undefined;
  error: Error | null;
  heading: ReactNode;
  view: ShownView;
  show: Show;
  /** The tag that the homes must have. Null shows all homes. */
  mark: number | null;
  onView: (view: ShownView) => void;
  onShow: (show: Show) => void;
  onMark: (mark: number | null) => void;
  onOpen: (home: number) => void;
}

/** What stands above the homes in every view: how many there are, the choice of view, and what is new. */
export function ViewTools(props: Props) {
  const { id, search, municipalities, fields, evaluation, error, heading, view, show, mark } = props;
  const showsHidden = show === "hidden";
  const isMarked = mark !== null;
  return (
    <>
      <div className="row tools">
        {heading}
        {search.wishes.length > 0 && !showsHidden && <ScoreKey />}
        <span className="row" role="group" aria-label="View">
          {VIEWS.map(([one, name, icon]) => (
            <button
              key={one}
              aria-pressed={view === one}
              onClick={() => {
                props.onView(one);
              }}
            >
              {icon} {name}
            </button>
          ))}
        </span>
        {view !== "groups" && <MarkChoice mark={mark} onChange={props.onMark} />}
        {view !== "groups" && !isMarked && (
          <button
            aria-pressed={showsHidden}
            onClick={() => {
              props.onShow(showsHidden ? "matches" : "hidden");
            }}
          >
            <EyeOff /> Show what the limits hide
          </button>
        )}
      </div>
      <CollectionBar id={id} search={search} municipalities={municipalities} />
      {evaluation && view !== "groups" && !isMarked && (
        <NewsBar
          search={id}
          evaluation={evaluation}
          fields={fields}
          show={show}
          onShow={props.onShow}
          onOpen={props.onOpen}
        />
      )}
      {error && <p role="alert">{error.message}</p>}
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
