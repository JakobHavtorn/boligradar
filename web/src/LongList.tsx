const MANY = 8;

/** The names in a list, or only their number and a way to see them when there are many. */
export function LongList({ names, many }: { names: string[]; many: string }) {
  if (names.length <= MANY) return <>{names.join(", ")}</>;
  return (
    <details className="long-list">
      <summary>
        {names.length} {many}
      </summary>
      {names.join(", ")}
    </details>
  );
}
