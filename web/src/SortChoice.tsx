import type { Field, Search } from "./api";
import { FieldOptions } from "./FieldOptions";
import { texts } from "./texts";

const SCORES = { score: "Score", best_score: "Best possible score" };

interface Props {
  fields: Map<string, Field>;
  sort: Search["sort"];
  /** Whether the search has wishes, and so scores. */
  hasScores: boolean;
  onSort: (sort: Search["sort"]) => void;
}

export function SortChoice({ fields, sort, hasScores, onSort }: Props) {
  return (
    <div className="row">
      <label className="row">
        Sort
        <select
          value={sort.field}
          onChange={(event) => {
            const field = event.target.value;
            onSort({ field, descending: field in SCORES || sort.descending });
          }}
        >
          {hasScores &&
            Object.entries(SCORES).map(([key, name]) => (
              <option key={key} value={key}>
                {name}
              </option>
            ))}
          <option value="tag">{texts().tags.tags}</option>
          <FieldOptions fields={[...fields.values()]} />
        </select>
      </label>
      <button
        aria-label={sort.descending ? "Highest first" : "Lowest first"}
        title={sort.descending ? "Highest first" : "Lowest first"}
        onClick={() => {
          onSort({ ...sort, descending: !sort.descending });
        }}
      >
        <span aria-hidden="true">{sort.descending ? "↓" : "↑"}</span>
      </button>
    </div>
  );
}
