import type { Field, Value } from "./api";
import type { AnswerTable as Table, NamedHome } from "./ask";
import { formatValue } from "./format";
import { HomeLink, type OpenHome } from "./HomeLink";
import { streetOf } from "./NamedText";

const SCORE = "score_of_100";
const NOT_APPLICABLE = "does not apply";

interface Props {
  table: Table;
  search: number;
  fields: Map<string, Field>;
  onOpen: OpenHome;
}

/** Homes beside each other. The values come from Boligradar, not from the model. */
export function AnswerTable({ table, search, fields, onOpen }: Props) {
  const columns = table.fields.map((key) => ({ key, field: fields.get(key) }));
  const isNumber = ({ key, field }: (typeof columns)[number]) => key === SCORE || field?.kind === "number";
  return (
    // The keyboard can only scroll what has the focus.
    // eslint-disable-next-line jsx-a11y/no-noninteractive-tabindex
    <div className="answer-table" role="region" aria-label="Table of homes" tabIndex={0}>
      <table>
        <thead>
          <tr>
            <th scope="col">Home</th>
            {columns.map((column) => (
              <th scope="col" key={column.key} className={isNumber(column) ? "number" : undefined}>
                {column.key === SCORE ? "Score" : (column.field?.label ?? column.key)}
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
      </table>
    </div>
  );
}

const Street = ({ home, search, onOpen }: { home: NamedHome } & Pick<Props, "search" | "onOpen">) => (
  <HomeLink search={search} home={home.id} onOpen={onOpen}>
    {streetOf(home)}
  </HomeLink>
);

function Cell({ value, field }: { value: Value | null; field: Field | undefined }) {
  if (value === null) return <Sign sign="?" says="unknown" className="unknown" />;
  if (value === NOT_APPLICABLE) return <Sign sign="–" says={NOT_APPLICABLE} className="not-applicable" />;
  return formatValue(field ?? { unit: "" }, value);
}

const Sign = ({ sign, says, className }: { sign: string; says: string; className: string }) => (
  <span className={className} title={says}>
    <span aria-hidden="true">{sign}</span>
    <span className="visually-hidden">{says}</span>
  </span>
);
