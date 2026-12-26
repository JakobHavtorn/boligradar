import type { Field, Home } from "./api";
import { formatValue } from "./format";
import { upperFirst, whyUnknown } from "./unknown";

/** An unknown value, with the reason. It looks the same everywhere, and never like "no". */
const Unknown = ({ why, isInWords }: { why: string; isInWords: boolean }) =>
  isInWords ? (
    <span className="unknown">{why}</span>
  ) : (
    <span className="unknown" title={upperFirst(why)}>
      <span aria-hidden="true">?</span>
      <span className="visually-hidden">{why}</span>
    </span>
  );

interface Props {
  field: Field;
  home: Home;
  fields: Map<string, Field>;
  /** Whether an unknown value is written out. A table has room for a sign only. */
  isInWords?: boolean;
}

/** The value of a field. Known, unknown and estimated values look different. */
export function FieldValue({ field, home, fields, isInWords = false }: Props) {
  const value = home.values[field.key] ?? null;
  if (value === null) return <Unknown why={whyUnknown(field, home, fields)} isInWords={isInWords} />;
  if (!field.is_estimate) return <>{formatValue(field, value)}</>;
  return (
    <span className="estimate" title="Estimate">
      {formatValue(field, typeof value === "number" ? Math.round(value) : value)}
    </span>
  );
}
