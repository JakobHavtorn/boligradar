import type { Field, Row, Search } from "./api";
import { Failures } from "./Failures";
import { FieldValue } from "./FieldValue";
import { HOME_TYPE_NAMES } from "./format";
import { NewsTags } from "./NewsTags";
import { ScoreBar } from "./ScoreBar";
import { useRowKeys } from "./useRowKeys";

const COLUMNS = [
  "price",
  "monthly_cost",
  "price_per_m2",
  "living_area",
  "plot_size",
  "rooms",
  "build_year",
  "energy_label",
  "days_on_market",
];

interface Props {
  rows: Row[];
  fields: Map<string, Field>;
  sort: Search["sort"];
  startAt: number | null;
  onSort: (sort: Search["sort"]) => void;
  onOpen: (id: number) => void;
}

/** All homes with their main fields. A press on a heading sorts by it, and a second press turns the order. */
export function HomeTable({ rows, fields, sort, startAt, onSort, onOpen }: Props) {
  const { list, itemProps } = useRowKeys<HTMLTableSectionElement>(
    rows.map((row) => row.id),
    startAt,
    onOpen,
  );
  const hasScores = rows.some((row) => row.score !== null);
  const columns = COLUMNS.flatMap((key) => fields.get(key) ?? []);
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            <th>Home</th>
            <th>Type</th>
            {hasScores && <SortHeading name="score" label="Score" sort={sort} onSort={onSort} isBestFirst />}
            {columns.map((field) => (
              <SortHeading key={field.key} name={field.key} label={field.label} sort={sort} onSort={onSort} />
            ))}
          </tr>
        </thead>
        <tbody ref={list}>
          {rows.map((row, index) => (
            <tr key={row.id} {...itemProps(row.id, index)}>
              <td>
                <b>{row.street}</b>
                <small>
                  {row.postcode} {row.city}
                </small>
                <NewsTags news={row.news} />
                <UnknownMarks row={row} />
                <TwiceMark row={row} />
                <Failures failures={row.failures} fields={fields} />
              </td>
              <td>{HOME_TYPE_NAMES[row.home_type]}</td>
              {hasScores && <td className="score-cell">{row.score && <ScoreBar score={row.score} />}</td>}
              {columns.map((field) => (
                <td key={field.key} className="number">
                  <FieldValue field={field} home={row} fields={fields} />
                </td>
              ))}
            </tr>
          ))}
        </tbody>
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
  return <small className="unknown-marks">Not known: {row.unknown.join(", ")}</small>;
}

/** Says that the list may show the same home twice. The page of the home names the other one. */
export function TwiceMark({ row }: { row: Row }) {
  return row.may_be_twice && <small className="unknown-marks">May be in the list twice</small>;
}
