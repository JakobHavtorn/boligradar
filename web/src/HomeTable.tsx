import type { Field, Row, Search } from "./api";
import { Failures } from "./Failures";
import { FieldValue } from "./FieldValue";
import { HOME_TYPE_NAMES } from "./format";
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
  const columns = COLUMNS.flatMap((key) => fields.get(key) ?? []);
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            <th>Home</th>
            <th>Type</th>
            {columns.map((field) => {
              const isSorted = sort.field === field.key;
              const order = sort.descending ? "descending" : "ascending";
              return (
                <th key={field.key} className="number" aria-sort={isSorted ? order : undefined}>
                  <button
                    onClick={() => {
                      onSort({ field: field.key, descending: isSorted && !sort.descending });
                    }}
                  >
                    {field.label}
                    {isSorted && <span aria-hidden="true">{sort.descending ? " ↓" : " ↑"}</span>}
                  </button>
                </th>
              );
            })}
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
                <UnknownMarks row={row} />
                <Failures failures={row.failures} fields={fields} />
              </td>
              <td>{HOME_TYPE_NAMES[row.home_type]}</td>
              {columns.map((field) => (
                <td key={field.key} className="number">
                  <FieldValue field={field} value={row.values[field.key]} />
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Names the limits that we could not check for a home. */
export function UnknownMarks({ row }: { row: Row }) {
  if (row.unknown.length === 0) return null;
  return <small className="unknown-marks">Not known: {row.unknown.join(", ")}</small>;
}
