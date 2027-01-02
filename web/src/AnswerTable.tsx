import type { ReactNode } from "react";
import { texts, write } from "./texts";

import type { Field, Value } from "./api";
import type { AnswerTable as Table, Comparison, NamedHome } from "./ask";
import { formatValue } from "./format";
import { HomeLink, type OpenHome } from "./HomeLink";
import { streetOf } from "./NamedText";

const SCORE = "score_of_100";
const NOT_APPLICABLE = "does not apply"; // the value that the server sends for such a cell

interface Props {
  table: Table;
  search: number;
  fields: Map<string, Field>;
  onOpen: OpenHome;
}

export const headingOf = (key: string, field: Field | undefined) =>
  key === SCORE ? texts().home.answerTable.score : field ? write(field.label) : key;

/** The value in words, for a table without signs. */
export const shownValue = (value: Value | null, field: Field | undefined) =>
  value === null ? texts().home.answerTable.unknown : formatValue(field ?? { unit: "" }, value);

/** Homes beside each other. The values come from Boligradar, not from the model. */
export function AnswerTable({ table, search, fields, onOpen }: Props) {
  const columns = table.fields.map((key) => ({ key, field: fields.get(key) }));
  const isNumber = ({ key, field }: (typeof columns)[number]) => key === SCORE || field?.kind === "number";
  return (
    <Frame label={texts().home.answerTable.ofHomes}>
      <thead>
        <tr>
          <th scope="col">{texts().home.answerTable.home}</th>
          {columns.map((column) => (
            <th scope="col" key={column.key} className={isNumber(column) ? "number" : undefined}>
              {headingOf(column.key, column.field)}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {table.rows.map(({ home, values }) => (
          <tr key={home.id}>
            <th scope="row">
              <Street home={home} search={search} onOpen={onOpen} />
            </th>
            {columns.map((column, at) => (
              <td key={column.key} className={isNumber(column) ? "number" : undefined}>
                <Cell value={values[at] ?? null} field={column.field} />
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </Frame>
  );
}

/** What a model put beside each other about one home. Boligradar checked its numbers. */
export function ComparisonTable({ comparison: { columns, rows } }: { comparison: Comparison }) {
  const classOf = (at: number) =>
    at > 0 && rows.some((row) => /^[-−+]?\d/.test(row[at] ?? "")) ? "number" : undefined;
  return (
    <Frame label={texts().home.answerTable.tableOf(columns[0] ?? "")}>
      <thead>
        <tr>
          {columns.map((column, at) => (
            <th scope="col" key={at} className={classOf(at)}>
              {column}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map(([name, ...cells], line) => (
          <tr key={line}>
            <th scope="row" className="row-name">
              {name}
            </th>
            {cells.map((cell, at) => (
              <td key={at} className={classOf(at + 1)}>
                {cell}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </Frame>
  );
}

const Frame = ({ label, children }: { label: string; children: ReactNode }) => (
  // The keyboard can only scroll what has the focus.
  // eslint-disable-next-line jsx-a11y/no-noninteractive-tabindex
  <div className="answer-table" role="region" aria-label={label} tabIndex={0}>
    <table>{children}</table>
  </div>
);

const Street = ({ home, search, onOpen }: { home: NamedHome } & Pick<Props, "search" | "onOpen">) => (
  <HomeLink search={home.search ?? search} home={home.id} onOpen={onOpen}>
    {streetOf(home)}
  </HomeLink>
);

function Cell({ value, field }: { value: Value | null; field: Field | undefined }) {
  if (value === null) return <Sign sign="?" says={texts().home.answerTable.unknown} className="unknown" />;
  if (value === NOT_APPLICABLE)
    return <Sign sign="–" says={texts().home.field.doesNotApply} className="not-applicable" />;
  return shownValue(value, field);
}

const Sign = ({ sign, says, className }: { sign: string; says: string; className: string }) => (
  <span className={className} title={says}>
    <span aria-hidden="true">{sign}</span>
    <span className="visually-hidden">{says}</span>
  </span>
);
