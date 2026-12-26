/** A value that no source states. It looks the same everywhere, and never like "no". */
export const Unknown = () => (
  <span className="unknown" title="Not stated">
    <span aria-hidden="true">?</span>
    <span className="visually-hidden">not stated</span>
  </span>
);

/** Shows a value, or that it is not stated. */
export function Stated<T>({ value, as }: { value: T | null; as: (value: T) => string }) {
  return value === null ? <Unknown /> : <>{as(value)}</>;
}
