import type { Field, Search } from "./api";
import { FieldOptions } from "./FieldOptions";
import { texts } from "./texts";

interface Props {
  fields: Map<string, Field>;
  sort: Search["sort"];
  /** Whether the search has wishes, and so scores. */
  hasScores: boolean;
  onSort: (sort: Search["sort"]) => void;
}

/** The scores that the list can sort by, as keys. */
const SCORES = ["score", "best_score"] as const;

export function SortChoice({ fields, sort, hasScores, onSort }: Props) {
  const said = texts().list.sort;
  return (
    <div className="row sort">
      <label className="row">
        {said.label}
        <select
          value={sort.field}
          onChange={(event) => {
            const field = event.target.value;
            onSort({ field, descending: (SCORES as readonly string[]).includes(field) || sort.descending });
          }}
        >
          {hasScores &&
            SCORES.map((key) => (
              <option key={key} value={key}>
                {key === "score" ? said.score : said.best}
              </option>
            ))}
          <option value="tag">{texts().tags.tags}</option>
          <FieldOptions fields={[...fields.values()]} />
        </select>
      </label>
      <button
        aria-label={sort.descending ? said.highest : said.lowest}
        title={sort.descending ? said.highest : said.lowest}
        onClick={() => {
          onSort({ ...sort, descending: !sort.descending });
        }}
      >
        <span aria-hidden="true">{sort.descending ? "↓" : "↑"}</span>
      </button>
    </div>
  );
}
