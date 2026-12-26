import type { Failure, Field } from "./api";
import { formatValue, OP_NAMES } from "./format";

/** Names the limits that hide a home, and by how much. */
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

function describe({ op, limit, over_by }: Failure, field: Field): string {
  const isList = Array.isArray(limit);
  const wanted = isList ? limit.join(", ") : limit === null ? "" : formatValue(field, limit);
  if (over_by === null) return `${field.label} is not ${OP_NAMES[op]} ${wanted}`.trim();
  const distance = formatValue(field, Math.ceil(over_by));
  return `${field.label} is ${distance} ${op === "<=" ? "over" : "under"} the limit of ${wanted}`;
}
