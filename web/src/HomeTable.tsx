import { Bot } from "lucide-react";
import type { ReactNode } from "react";

import type { Field, Row, Search } from "./api";
import { Failures } from "./Failures";
import { FieldValue } from "./FieldValue";

import { NewsTags } from "./NewsTags";
import { PickBox } from "./PickControls";
import type { Picks } from "./picks";
import { RedFlagMarks } from "./RedFlags";
import { ScoreBar } from "./ScoreBar";
import { StarBox, TagMarks } from "./TagControls";
import { useTags } from "./tags";
import { useRowKeys } from "./useRowKeys";
import { texts, write } from "./texts";

const COLUMNS = [
  "price",
  "monthly_cost",
  "price_per_m2",
  "price_vs_similar",
  "weekly_travel",
  "living_area",
  "plot_size",
  "rooms",
  "build_year",
  "energy_label",
  "days_on_market",
];

export interface TableGroup {
  key: string;
  /** Without a name, the group has no heading. */
  name?: string;
  text?: string;
  rows: Row[];
  /** What stands below the homes of the group. */
  more?: ReactNode;
}

interface Props {
  groups: TableGroup[];
  fields: Map<string, Field>;
  sort: Search["sort"];
  startAt: number | null;
  picks: Picks;
  onSort: (sort: Search["sort"]) => void;
  onOpen: (id: number) => void;
}

/** All homes with their main fields. A press on a heading sorts by it, and a second press turns the order. */
export function HomeTable({ groups, fields, sort, startAt, picks, onSort, onOpen }: Props) {
  const rows = groups.flatMap((group) => group.rows);
  const tags = useTags();
  const said = texts().list.table;
  const { list, itemProps } = useRowKeys<HTMLTableElement>({
    ids: rows.map((row) => row.id),
    startAt,
    onOpen,
    actions: { x: picks.toggle, f: tags.toggleFavourite },
  });
  const starts = groups.map((_, at) => groups.slice(0, at).reduce((sum, one) => sum + one.rows.length, 0));
  const hasScores = rows.some((row) => row.score !== null);
  const columns = COLUMNS.flatMap((key) => fields.get(key) ?? []);
  const width = columns.length + (hasScores ? 4 : 3);
  return (
    <div className="scroll">
      <table ref={list}>
        <thead>
          <tr>
            <th>
              <span className="visually-hidden">{said.favouriteAndPick}</span>
            </th>
            <th>{said.home}</th>
            <th>{said.type}</th>
            {hasScores && (
              <SortHeading name="score" label={said.score} sort={sort} onSort={onSort} isBestFirst />
            )}
            {columns.map((field) => (
              <SortHeading
                key={field.key}
                name={field.key}
                label={write(field.label)}
                sort={sort}
                onSort={onSort}
              />
            ))}
          </tr>
        </thead>
        {groups.map((group, at) => (
          <tbody key={group.key}>
            {group.name !== undefined && (
              <tr className="group-row">
                <th colSpan={width} scope="rowgroup">
                  <h2>{group.name}</h2> <small>{group.text}</small>
                </th>
              </tr>
            )}
            {group.rows.map((row, index) => (
              <tr key={row.id} {...itemProps(row.id, (starts[at] ?? 0) + index)}>
                <td className="marks-cell">
                  <StarBox home={row} tags={tags} />
                  <PickBox home={row} picks={picks} />
                </td>
                <td>
                  <b>{row.street}</b>
                  <ReadMark row={row} />
                  <small>
                    {row.postcode} {row.city}
                  </small>
                  <StatusMark row={row} />
                  <PerhapsMark row={row} />
                  <RedFlagMarks flags={row.red_flags} />
                  <NewsTags news={row.news} />
                  <TagMarks home={row} tags={tags} />
                  <UnknownMarks row={row} />
                  <OutsideMark row={row} />
                  <TwiceMark row={row} />
                  <Failures failures={row.failures} fields={fields} />
                </td>
                <td>{texts().homeTypes[row.home_type]}</td>
                {hasScores && <td className="score-cell">{row.score && <ScoreBar score={row.score} />}</td>}
                {columns.map((field) => (
                  <td key={field.key} className="number">
                    <FieldValue field={field} home={row} />
                  </td>
                ))}
              </tr>
            ))}
            {group.more && (
              <tr className="group-row">
                <td colSpan={width}>{group.more}</td>
              </tr>
            )}
          </tbody>
        ))}
      </table>
    </div>
  );
}

interface HeadingProps extends Pick<Props, "sort" | "onSort"> {
  name: string;
  label: string;
  /** The first press puts the highest value first. */
  isBestFirst?: boolean;
}

function SortHeading({ name, label, sort, onSort, isBestFirst = false }: HeadingProps) {
  const isSorted = sort.field === name;
  const order = sort.descending ? "descending" : "ascending";
  return (
    <th className={isBestFirst ? undefined : "number"} aria-sort={isSorted ? order : undefined}>
      <button
        onClick={() => {
          onSort({ field: name, descending: isSorted ? !sort.descending : isBestFirst });
        }}
      >
        {label}
        {isSorted && <span aria-hidden="true">{sort.descending ? " ↓" : " ↑"}</span>}
      </button>
    </th>
  );
}

/** Names the limits that we could not check for a home. */
export function UnknownMarks({ row }: { row: Row }) {
  if (row.unknown.length === 0) return null;
  return (
    <small className="unknown-marks">{texts().list.table.notKnown(row.unknown.map(write).join(", "))}</small>
  );
}

/** Says that the list may show the same home twice. The page of the home names the other one. */
export function TwiceMark({ row }: { row: Row }) {
  return row.may_be_twice && <small className="unknown-marks">{texts().list.table.twice}</small>;
}

/** A small sign that a model has read the home. */
export function ReadMark({ row }: { row: Row }) {
  if (!row.read_by_model) return null;
  const words = texts().readByModel;
  return (
    <span className="read-mark" role="img" aria-label={words} title={words}>
      <Bot aria-hidden="true" />
    </span>
  );
}

/** Says that the home is sold or no longer for sale. It shows because the user chose it. */
export function StatusMark({ row }: { row: Row }) {
  if (row.status === "for_sale") return null;
  return <span className="tag gone">{texts().statuses[row.status] ?? row.status}</span>;
}

/** Says that the site of the seller no longer shows the home, while an index still lists it. */
export function PerhapsMark({ row }: { row: Row }) {
  if (!row.perhaps_gone) return null;
  return <span className="tag perhaps">{texts().perhapsGone}</span>;
}

/** Says why the search does not count the home: its regions, or the type that it asks for. */
export function OutsideMark({ row }: { row: Row }) {
  if (row.outside === null) return null;
  return <small className="outside-mark">{texts().marks.outside[row.outside]}</small>;
}
