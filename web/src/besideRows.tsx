import type { ReactNode } from "react";

import type { Field, House, Sentence } from "./api";
import { FieldValue } from "./FieldValue";
import { formatNumber, formatValue } from "./format";
import { newestRating, ratingNames } from "./assessments";
import { PointsBar, ScoreBar } from "./ScoreBar";
import { texts, write } from "./texts";
import { isDistance, isTravelField, minutesOf, placeOf, wayNames } from "./travel";
import { upperFirst, whyNoAmount } from "./unknown";
import { groupNames } from "./wishes";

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
/** Built at each use, so that it speaks the language of the page. */
const notApplicable = (): Cell => ({
  state: "not_applicable",
  content: <span className="not-applicable">{texts().common.doesNotApply}</span>,
});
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
  const said = texts().beside;
  const title = said.score;
  if (houses.every((house) => house.score === null)) return { title, rows: [] };
  const total = houses.map(({ score }): Cell => {
    if (!score) return notApplicable();
    const text = `${score.points === null ? "" : Math.round(score.points)} ${Math.round(score.best)}`;
    const content = <ScoreBar score={score} />;
    return score.points === null ? { state: "unknown", content } : known(text, content);
  });
  const names = Object.entries(groupNames()).filter(([key]) =>
    houses.some((house) => house.score_groups.some(({ group }) => group === key)),
  );
  const groups = names.map(([key, label]): BesideRow => ({
    label,
    cells: houses.map((house) => {
      const own = house.score_groups.find(({ group }) => group === key);
      if (!own) return notApplicable();
      if (own.parts.every((part) => part.points === null)) {
        return unknown(said.notKnownUpTo(points.format(own.most)));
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
  return { title, rows: [{ label: said.total, cells: total }, ...groups] };
}

/** The labels of all homes together, in the order in which they come, each once. */
const labelsOf = (lists: { label: Sentence }[][]) => [
  ...new Map(lists.flat().map((one) => [one.label.key, one.label])).values(),
];

function costSection(houses: House[], fields: Map<string, Field>): RowSection {
  const said = texts().beside;
  const total = houses.map(({ costs }): Cell =>
    costs.monthly_total === null
      ? unknown(said.atLeast(kr(costs.monthly_known)))
      : estimate(kr(costs.monthly_total)),
  );
  const parts = labelsOf(houses.map((house) => house.costs.monthly)).map((label): BesideRow => ({
    label: write(label),
    cells: houses.map((house) => {
      const part = house.costs.monthly.find((one) => one.label.key === label.key);
      if (!part) return notApplicable();
      if (part.amount === null) return unknown(whyNoAmount(part, house));
      return part.is_estimate ? estimate(kr(part.amount)) : known(kr(part.amount));
    }),
  }));
  const remarks = labelsOf(houses.map((house) => house.costs.remarks)).map((label): BesideRow => ({
    label: write(label),
    cells: houses.map((house) => {
      const remark = house.costs.remarks.find((one) => one.label.key === label.key);
      if (!remark) return notApplicable();
      const content = (
        <small>
          {write(remark.text)}
          {remark.quotes.map((quote) => (
            <q key={quote} lang="da">
              {quote}
            </q>
          ))}
        </small>
      );
      return remark.is_known ? known(write(remark.text), content) : { state: "unknown", content };
    }),
  }));
  const field = fields.get("monthly_cost");
  const title = field ? write(field.label) : said.monthlyCost;
  return { title, rows: [{ label: said.total, cells: total }, ...parts, ...remarks] };
}

function travelSection(houses: House[], fields: Map<string, Field>): RowSection {
  const said = texts().beside;
  const own = [...fields.values()].filter(isTravelField);
  const times = own.filter((field) => !isDistance(field)).map((field) => valueRow(field, houses));
  const names = houses.flatMap(({ travel }) => travel?.trips.map(({ name }) => name) ?? []);
  const trips = [...new Set(names)].map((name): BesideRow => ({
    label: name,
    cells: houses.map((house) => {
      const trip = house.travel?.trips.find((one) => one.name === name);
      if (!trip)
        return unknown(house.reasons.weekly_travel ? write(house.reasons.weekly_travel) : said.notKnown);
      if (!trip.way) return unknown(said.noRoute);
      return known(`${minutesOf(trip.way.minutes)} ${wayNames()[trip.way.mode]}`);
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
  return { title: said.neighbourhood, rows: [...times, ...trips, ...distances] };
}

/** The fields in the order and with the names of the page of a home. */
function fieldSection(houses: House[], fields: Map<string, Field>): RowSection {
  const all = [...fields.values()].filter((field) => !isTravelField(field));
  const applies = (field: Field) => houses.some((house) => !house.not_applicable.includes(field.key));
  const others = all.filter((field) => !applies(field)).map((field) => write(field.label));
  const rows = all.filter(applies).map((field) => valueRow(field, houses));
  return {
    title: texts().beside.allValues,
    rows,
    ...(others.length > 0 && { text: texts().beside.noneApplies(others.join("; ")) }),
  };
}

const valueRow = (field: Field, houses: House[]): BesideRow => ({
  label: write(field.label),
  cells: houses.map((house): Cell => {
    if (house.not_applicable.includes(field.key)) return notApplicable();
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
      return rating === null
        ? unknown(texts().beside.notRated)
        : known(ratingNames()[rating] ?? String(rating));
    }),
  }));
  return { title: texts().beside.assessment, rows };
}

function noteSection(houses: House[]): RowSection {
  const said = texts().beside;
  const none = <span className="not-applicable">{said.none}</span>;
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
    title: said.notes,
    rows: [
      { label: said.notesRow, cells: notes },
      { label: said.openQuestions, cells: questions },
    ],
  };
}
