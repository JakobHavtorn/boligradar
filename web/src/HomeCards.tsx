import { useEffect, type HTMLAttributes, type RefCallback } from "react";

import type { Field, Row } from "./api";
import { Failures } from "./Failures";

import { besideOthers } from "./comparison";
import { FieldValue } from "./FieldValue";
import { ReadMark, StatusMark, PerhapsMark, OutsideMark, TwiceMark, UnknownMarks } from "./HomeTable";
import { NewsTags } from "./NewsTags";
import { PickBox } from "./PickControls";
import type { Picks } from "./picks";
import { RedFlagMarks } from "./RedFlags";
import { ScoreBar } from "./ScoreBar";
import { StarBox, TagMarks } from "./TagControls";
import { useTags, type Tags } from "./tags";
import { upperFirst, whyUnknown } from "./unknown";
import { useRowKeys } from "./useRowKeys";
import { texts } from "./texts";

interface Props {
  rows: Row[];
  fields: Map<string, Field>;
  onOpen: (id: number) => void;
  /** The home that stands out, here and on the map. */
  chosen?: number | null;
  onChoose?: (id: number) => void;
  /** The mouse is over a home, or over none. */
  onPoint?: (id: number | null) => void;
  /** Without it, the user cannot pick homes here. */
  picks?: Picks;
}

/** The ranked homes in a narrow column, beside the map or the open search editor. */
export function HomeCards({ rows, fields, onOpen, chosen = null, onChoose, onPoint, picks }: Props) {
  const tags = useTags();
  const { list, itemProps } = useRowKeys<HTMLUListElement>({
    ids: rows.map((row) => row.id),
    startAt: chosen,
    onOpen,
    onCurrent: onChoose,
    actions: { x: picks?.toggle, f: tags.toggleFavourite },
  });
  // The user can choose a home on the map, and its card must then be in sight.
  useEffect(() => {
    list.current?.querySelector('[aria-current="true"]')?.scrollIntoView({ block: "nearest" });
  }, [list, chosen, rows]);
  return (
    <ul className="cards" ref={list}>
      {rows.map((row, index) => (
        <HomeCard
          key={row.id}
          row={row}
          fields={fields}
          picks={picks}
          tags={tags}
          isChosen={row.id === chosen}
          onPoint={onPoint}
          itemProps={itemProps(row.id, index)}
        />
      ))}
    </ul>
  );
}

interface CardProps {
  row: Row;
  fields: Map<string, Field>;
  picks?: Picks | undefined;
  tags: Tags;
  isChosen?: boolean;
  /** Whether to say how the price lies beside similar homes. */
  showsComparison?: boolean;
  onPoint?: Props["onPoint"];
  itemProps: HTMLAttributes<HTMLLIElement> & { ref: RefCallback<HTMLElement> };
}

export function HomeCard(props: CardProps) {
  const { row, fields, picks, tags, isChosen = false, showsComparison = false, onPoint, itemProps } = props;
  const show = (key: string) => {
    const field = fields.get(key);
    return field && <FieldValue field={field} home={row} />;
  };
  return (
    <li
      aria-current={isChosen}
      onMouseEnter={() => onPoint?.(row.id)}
      onMouseLeave={() => onPoint?.(null)}
      {...itemProps}
    >
      <span className="card-head">
        <b>{row.street}</b>
        <ReadMark row={row} />
        <StarBox home={row} tags={tags} />
        {picks && <PickBox home={row} picks={picks} />}
      </span>
      <small>
        {row.city}, {texts().homeTypes[row.home_type].toLowerCase()},{" "}
        {show(row.home_type === "plot" ? "plot_size" : "living_area")}
      </small>
      <StatusMark row={row} />
      <PerhapsMark row={row} />
      <span className="row spread">
        <b>{show("price")}</b>
        <small>{show("monthly_cost")}</small>
      </span>
      {fields.has("weekly_travel") && !row.not_applicable.includes("weekly_travel") && (
        <small>
          {texts().list.travel} {show("weekly_travel")}
        </small>
      )}
      {row.score && <ScoreBar score={row.score} />}
      {showsComparison && <BesideSimilar row={row} fields={fields} />}
      <RedFlagMarks flags={row.red_flags} />
      <NewsTags news={row.news} />
      <TagMarks home={row} tags={tags} />
      <UnknownMarks row={row} />
      <OutsideMark row={row} />
      <TwiceMark row={row} />
      <Failures failures={row.failures} fields={fields} />
    </li>
  );
}

function BesideSimilar({ row, fields }: { row: Row; fields: Map<string, Field> }) {
  const field = fields.get("price_vs_similar");
  if (!field) return null;
  const value = row.values[field.key];
  if (typeof value === "number") return <small>{upperFirst(besideOthers(field, row, value))}</small>;
  return <small>{upperFirst(whyUnknown(field, row))}</small>;
}
