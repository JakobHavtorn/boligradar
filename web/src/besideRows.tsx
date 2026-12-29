import type { ReactNode } from "react";

import type { Field, House } from "./api";
import { FieldValue } from "./FieldValue";
import { formatNumber, formatValue } from "./format";
import { newestRating, RATING_NAMES } from "./assessments";
import { PointsBar, ScoreBar } from "./ScoreBar";
import { isDistance, isTravelField, minutesOf, placeOf, WAY_NAMES } from "./travel";
import { upperFirst, whyNoAmount } from "./unknown";
import { GROUP_NAMES } from "./wishes";

/** What one home has in a row. `value` is what the user sees, to tell whether homes differ. */
interface Cell {
  state: "known" | "unknown" | "not_applicable";
  value?: string;
  content: ReactNode;
}

export interface BesideRow {
  label: string;
  cells: Cell[];
}

export interface RowSection {
  title: string;
  rows: BesideRow[];
  /** What the rows leave out. */
  text?: string;
}

const known = (value: string, content: ReactNode = value): Cell => ({ state: "known", value, content });
const unknown = (why: string): Cell => ({
  state: "unknown",
  content: <span className="unknown">{why}</span>,
});
const NOT_APPLICABLE: Cell = {
  state: "not_applicable",
  content: <span className="not-applicable">does not apply</span>,
};
const estimate = (text: string) => known(text, <span className="estimate">{text}</span>);
const kr = (amount: number) => `${formatNumber(Math.round(amount))} kr.`;

/**
 * Whether the homes of a row are the same.
 * An unknown value is never equal to anything. When no home has a known value, we cannot tell.
 */
export function likeness({ cells }: BesideRow): "equal" | "different" | "unknown" {
  const [first] = cells;
  if (!first || cells.every((cell) => cell.state === "unknown")) return "unknown";
  const isEqual = cells.every((cell) => cell.state === first.state && cell.value === first.value);
  return isEqual ? "equal" : "different";
}

/** Everything that we compare, in sections. */
export const sectionsOf = (houses: House[], fields: Map<string, Field>): RowSection[] =>
  [
    scoreSection(houses),
    costSection(houses, fields),
    travelSection(houses, fields),
    fieldSection(houses, fields),
    assessmentSection(houses),
    noteSection(houses),
  ].filter((section) => section.rows.length > 0);

const points = new Intl.NumberFormat("da-DK", { maximumFractionDigits: 1 });

function scoreSection(houses: House[]): RowSection {
  const title = "Score";
  if (houses.every((house) => house.score === null)) return { title, rows: [] };
  const total = houses.map(({ score }): Cell => {
    if (!score) return NOT_APPLICABLE;
    const text = `${score.points === null ? "" : Math.round(score.points)} ${Math.round(score.best)}`;
    const content = <ScoreBar score={score} />;
    return score.points === null ? { state: "unknown", content } : known(text, content);
  });
  const names = Object.entries(GROUP_NAMES).filter(([key]) =>
    houses.some((house) => house.score_groups.some(({ group }) => group === key)),
  );
  const groups = names.map(([key, label]): BesideRow => ({
    label,
    cells: houses.map((house) => {
      const own = house.score_groups.find(({ group }) => group === key);
      if (!own) return NOT_APPLICABLE;
      if (own.parts.every((part) => part.points === null)) {
        return unknown(`not known, up to ${points.format(own.most)}`);
      }
      const text = `${points.format(own.points)} of ${points.format(own.most)}`;
      return known(
        `${text} ${points.format(own.unknown)}`,
        <>
          {text}
          <PointsBar known={own.points} unknown={own.unknown} most={own.most} />
        </>,
      );
    }),
  }));
  return { title, rows: [{ label: "Total", cells: total }, ...groups] };
}

/** The labels of all homes together, in the order in which they come. */
const labelsOf = (lists: { label: string }[][]) => [...new Set(lists.flat().map(({ label }) => label))];

function costSection(houses: House[], fields: Map<string, Field>): RowSection {
  const total = houses.map(({ costs }): Cell =>
    costs.monthly_total === null
      ? unknown(`at least ${kr(costs.monthly_known)}`)
      : estimate(kr(costs.monthly_total)),
  );
  const parts = labelsOf(houses.map((house) => house.costs.monthly)).map((label): BesideRow => ({
    label,
    cells: houses.map((house) => {
      const part = house.costs.monthly.find((one) => one.label === label);
      if (!part) return NOT_APPLICABLE;
      if (part.amount === null) return unknown(whyNoAmount(part, house));
      return part.is_estimate ? estimate(kr(part.amount)) : known(kr(part.amount));
    }),
  }));
  const remarks = labelsOf(houses.map((house) => house.costs.remarks)).map((label): BesideRow => ({
    label,
    cells: houses.map((house) => {
      const remark = house.costs.remarks.find((one) => one.label === label);
      if (!remark) return NOT_APPLICABLE;
      const content = (
        <small>
          {remark.text}
          {remark.quotes.map((quote) => (
            <q key={quote} lang="da">
              {quote}
            </q>
          ))}
        </small>
      );
      return remark.is_known ? known(remark.text, content) : { state: "unknown", content };
    }),
  }));
  const title = fields.get("monthly_cost")?.label ?? "Monthly cost";
  return { title, rows: [{ label: "Total", cells: total }, ...parts, ...remarks] };
}

function travelSection(houses: House[], fields: Map<string, Field>): RowSection {
  const own = [...fields.values()].filter(isTravelField);
  const times = own.filter((field) => !isDistance(field)).map((field) => valueRow(field, houses));
  const names = houses.flatMap(({ travel }) => travel?.trips.map(({ name }) => name) ?? []);
  const trips = [...new Set(names)].map((name): BesideRow => ({
    label: name,
    cells: houses.map((house) => {
      const trip = house.travel?.trips.find((one) => one.name === name);
      if (!trip) return unknown(house.reasons.weekly_travel ?? "not known");
      if (!trip.way) return unknown("no route");
      return known(`${minutesOf(trip.way.minutes)} ${WAY_NAMES[trip.way.mode]}`);
    }),
  }));
  const distances = own.filter(isDistance).map((field): BesideRow => {
    const row = valueRow(field, houses);
    return {
      label: upperFirst(placeOf(field)),
      cells: row.cells.map((cell, at) => {
        const name = houses[at]?.near.find((one) => one.field === field.key)?.name;
        if (cell.state !== "known" || !name) return cell;
        const content = (
          <>
            {cell.content} <small>{name}</small>
          </>
        );
        return { ...cell, content };
      }),
    };
  });
  return { title: "Places and trips", rows: [...times, ...trips, ...distances] };
}

/** The fields in the order and with the names of the page of a home. */
function fieldSection(houses: House[], fields: Map<string, Field>): RowSection {
  const all = [...fields.values()].filter((field) => !isTravelField(field));
  const applies = (field: Field) => houses.some((house) => !house.not_applicable.includes(field.key));
  const others = all.filter((field) => !applies(field)).map((field) => field.label);
  const rows = all.filter(applies).map((field) => valueRow(field, houses));
  return {
    title: "All values",
    rows,
    ...(others.length > 0 && { text: `Does not apply to any of these homes: ${others.join("; ")}.` }),
  };
}

const valueRow = (field: Field, houses: House[]): BesideRow => ({
  label: field.label,
  cells: houses.map((house): Cell => {
    if (house.not_applicable.includes(field.key)) return NOT_APPLICABLE;
    const value = house.values[field.key] ?? null;
    const content = <FieldValue field={field} home={house} isInWords />;
    if (value === null) return { state: "unknown", content };
    const isRounded = field.is_estimate && typeof value === "number";
    return known(formatValue(field, isRounded ? Math.round(value) : value), content);
  }),
});

function assessmentSection(houses: House[]): RowSection {
  const people = [...new Set(houses.flatMap(({ assessments }) => assessments.map(({ person }) => person)))];
  const rows = people.map((person): BesideRow => ({
    label: person,
    cells: houses.map((house) => {
      const rating = newestRating(house.assessments, person);
      return rating === null ? unknown("not rated") : known(RATING_NAMES[rating] ?? String(rating));
    }),
  }));
  return { title: "Assessment", rows };
}

function noteSection(houses: House[]): RowSection {
  const none = <span className="not-applicable">none</span>;
  const notes = houses.map(({ notes: { text } }) =>
    known(text, text ? <span className="note-text">{text}</span> : none),
  );
  const questions = houses.map(({ notes: { questions: asked } }) => {
    const open = asked.filter((one) => !one.is_answered).map((one) => one.text);
    return known(
      open.join("\n"),
      open.length > 0 ? <span className="note-text">{open.join("\n")}</span> : none,
    );
  });
  return {
    title: "Your notes",
    rows: [
      { label: "Notes", cells: notes },
      { label: "Open questions for the agent", cells: questions },
    ],
  };
}
