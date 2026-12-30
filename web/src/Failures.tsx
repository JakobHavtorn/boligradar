import type { Failure, Field } from "./api";
import { formatValue } from "./format";
import { texts } from "./texts";

/** Names the limits that hide a home, the value of the home, and by how much it misses. */
export function Failures({ failures, fields }: { failures: Failure[]; fields: Map<string, Field> }) {
  if (failures.length === 0) return null;
  return (
    <ul className="failures">
      {failures.map((failure, index) => {
        const field = fields.get(failure.field);
        return field && <li key={index}>{describe(failure, field)}</li>;
      })}
    </ul>
  );
}

function describe({ op, limit, value, is_least }: Failure, field: Field): string {
  if (value === null) return `${field.label} is unknown, and this search hides homes where it is unknown`;
  const wanted = Array.isArray(limit) ? limit.join(", ") : limit === null ? "" : formatValue(field, limit);
  if (typeof value !== "number" || typeof limit !== "number" || op === "=") {
    return `${field.label} is ${formatValue(field, value)}, not ${texts().ops[op]} ${wanted}`;
  }
  const shown = roundUnlessEqual(value, limit, field);
  const distance = formatValue(field, Math.abs(shown - limit));
  const side = op === "<=" ? "over" : "under";
  const amount = `${is_least ? "at least " : ""}${formatValue(field, shown)}`;
  return `${field.label} is ${amount}, which is ${distance} ${side} your limit of ${wanted}`;
}

/** Whole kroner, as on the rest of the page. A value just past its limit keeps its decimals. */
function roundUnlessEqual(value: number, limit: number, field: Field): number {
  const rounded = field.unit.startsWith("kr") ? Math.round(value) : value;
  return rounded === limit ? value : rounded;
}
