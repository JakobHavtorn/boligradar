import { useEffect } from "react";

import type { Field, Row } from "./api";
import { Failures } from "./Failures";
import { HOME_TYPE_NAMES } from "./format";
import { FieldValue } from "./FieldValue";
import { TwiceMark, UnknownMarks } from "./HomeTable";
import { NewsTags } from "./NewsTags";
import { ScoreBar } from "./ScoreBar";
import { useRowKeys } from "./useRowKeys";

interface Props {
  rows: Row[];
  fields: Map<string, Field>;
  onOpen: (id: number) => void;
  /** The home that stands out, here and on the map. */
  chosen?: number | null;
  onChoose?: (id: number) => void;
  /** The mouse is over a home, or over none. */
  onPoint?: (id: number | null) => void;
}

/** The ranked homes in a narrow column, beside the map or the open search editor. */
export function HomeCards({ rows, fields, onOpen, chosen = null, onChoose, onPoint }: Props) {
  const { list, itemProps } = useRowKeys<HTMLUListElement>(
    rows.map((row) => row.id),
    chosen,
    onOpen,
    onChoose,
  );
  // The user can choose a home on the map, and its card must then be in sight.
  useEffect(() => {
    list.current?.querySelector('[aria-current="true"]')?.scrollIntoView({ block: "nearest" });
  }, [list, chosen, rows]);
  const show = (row: Row, key: string) => {
    const field = fields.get(key);
    return field && <FieldValue field={field} home={row} fields={fields} />;
  };
  return (
    <ul className="cards" ref={list}>
      {rows.map((row, index) => (
        <li
          key={row.id}
          aria-current={row.id === chosen}
          onMouseEnter={() => onPoint?.(row.id)}
          onMouseLeave={() => onPoint?.(null)}
          {...itemProps(row.id, index)}
        >
          <b>{row.street}</b>
          <small>
            {row.city}, {HOME_TYPE_NAMES[row.home_type].toLowerCase()}, {show(row, "living_area")}
          </small>
          <span className="row spread">
            <b>{show(row, "price")}</b>
            <small>{show(row, "monthly_cost")}</small>
          </span>
          {row.score && <ScoreBar score={row.score} />}
          <NewsTags news={row.news} />
          <UnknownMarks row={row} />
          <TwiceMark row={row} />
          <Failures failures={row.failures} fields={fields} />
        </li>
      ))}
    </ul>
  );
}
