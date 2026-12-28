import type { Field, Home } from "./api";
import { besideOthers, countOthers, distance } from "./comparison";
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

/** The home cannot have this value, so it is not missing. It never looks like an unknown one. */
const NotApplicable = ({ isInWords }: { isInWords: boolean }) =>
  isInWords ? (
    <span className="not-applicable">does not apply</span>
  ) : (
    <span className="not-applicable" title="Does not apply">
      <span aria-hidden="true">–</span>
      <span className="visually-hidden">does not apply</span>
    </span>
  );

interface Props {
  field: Field;
  home: Home;
  fields: Map<string, Field>;
  /** Whether an unknown value is written out. A table has room for a sign only. */
  isInWords?: boolean;
}

/** The value of a field. Known, unknown and estimated values, and those that a model read, look different. */
export function FieldValue({ field, home, fields, isInWords = false }: Props) {
  if (home.not_applicable.includes(field.key)) return <NotApplicable isInWords={isInWords} />;
  const value = home.values[field.key] ?? null;
  if (value === null) return <Unknown why={whyUnknown(field, home, fields)} isInWords={isInWords} />;
  if (field.compared_with && typeof value === "number") {
    if (isInWords) return <>{besideOthers(field, home, value)}</>;
    return (
      <>
        {distance(value)}
        <small>{countOthers(field, home)}</small>
      </>
    );
  }
  if (home.from_model.includes(field.key)) {
    const isFromPhoto = home.from_photo.includes(field.key);
    return (
      <span
        className={isFromPhoto ? "read seen" : "read"}
        title={
          isFromPhoto ? "A model saw it in a photo, so it is less certain" : "A model read it in the text"
        }
      >
        {formatValue(field, value)}
      </span>
    );
  }
  if (!field.is_estimate && !home.estimated.includes(field.key)) return <>{formatValue(field, value)}</>;
  return (
    <span className="estimate" title="Estimate">
      {formatValue(field, typeof value === "number" ? Math.round(value) : value)}
    </span>
  );
}
