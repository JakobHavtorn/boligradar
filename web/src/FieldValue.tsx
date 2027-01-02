import type { Field, Home } from "./api";
import { besideOthers, countOthers, distance } from "./comparison";
import { formatValue } from "./format";
import { texts } from "./texts";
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
const NotApplicable = ({ isInWords }: { isInWords: boolean }) => {
  const words = texts().home.field.doesNotApply;
  return isInWords ? (
    <span className="not-applicable">{words}</span>
  ) : (
    <span className="not-applicable" title={upperFirst(words)}>
      <span aria-hidden="true">–</span>
      <span className="visually-hidden">{words}</span>
    </span>
  );
};

interface Props {
  field: Field;
  home: Home;
  /** Whether an unknown value is written out. A table has room for a sign only. */
  isInWords?: boolean;
}

/** The value of a field. Known, unknown and estimated values, and those that a model read, look different. */
export function FieldValue({ field, home, isInWords = false }: Props) {
  const words = texts().home.field;
  if (home.not_applicable.includes(field.key)) return <NotApplicable isInWords={isInWords} />;
  const value = home.values[field.key] ?? null;
  if (value === null) return <Unknown why={whyUnknown(field, home)} isInWords={isInWords} />;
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
        title={isFromPhoto ? words.seenInPhoto : words.readInText}
      >
        {formatValue(field, value)}
      </span>
    );
  }
  if (!field.is_estimate && !home.estimated.includes(field.key)) return <>{formatValue(field, value)}</>;
  return (
    <span className="estimate" title={words.estimate}>
      {formatValue(field, typeof value === "number" ? Math.round(value) : value)}
    </span>
  );
}
