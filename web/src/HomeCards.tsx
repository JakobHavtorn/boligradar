import type { Field, Row } from "./api";
import { formatValue, HOME_TYPE_NAMES } from "./format";
import { UnknownMarks } from "./HomeTable";
import { Stated } from "./Unknown";
import { useRowKeys } from "./useRowKeys";

interface Props {
  rows: Row[];
  fields: Map<string, Field>;
  onOpen: (id: number) => void;
}

/** The ranked homes in a narrow column, beside the open search editor. */
export function HomeCards({ rows, fields, onOpen }: Props) {
  const { list, itemProps } = useRowKeys<HTMLUListElement>(
    rows.map((row) => row.id),
    null,
    onOpen,
  );
  const show = (row: Row, key: string) => {
    const field = fields.get(key);
    return field && <Stated value={row.values[key] ?? null} as={(value) => formatValue(field, value)} />;
  };
  return (
    <ul className="cards" ref={list}>
      {rows.map((row, index) => (
        <li key={row.id} {...itemProps(row.id, index)}>
          <b>{row.street}</b>
          <small>
            {row.city}, {HOME_TYPE_NAMES[row.home_type].toLowerCase()}, {show(row, "living_area")}
          </small>
          <b>{show(row, "price")}</b>
          <UnknownMarks row={row} />
        </li>
      ))}
    </ul>
  );
}
