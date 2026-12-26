import type { Field, Value } from "./api";
import { formatValue } from "./format";

/** A value that no source states. It looks the same everywhere, and never like "no". */
const Unknown = ({ isInWords }: { isInWords: boolean }) =>
  isInWords ? (
    <span className="unknown">not stated</span>
  ) : (
    <span className="unknown" title="Not stated">
      <span aria-hidden="true">?</span>
      <span className="visually-hidden">not stated</span>
    </span>
  );

interface Props {
  field: Field;
  value: Value | null | undefined;
  /** Whether an unknown value is written out. A table has room for a sign only. */
  isInWords?: boolean;
}

/** The value of a field. Known, unknown and estimated values look different. */
export function FieldValue({ field, value, isInWords = false }: Props) {
  if (value === null || value === undefined) return <Unknown isInWords={isInWords} />;
  if (!field.is_estimate) return <>{formatValue(field, value)}</>;
  return (
    <span className="estimate" title="Estimate">
      {formatValue(field, typeof value === "number" ? Math.round(value) : value)}
    </span>
  );
}
