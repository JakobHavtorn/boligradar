import type { Field, Search } from "./api";

interface Props {
  fields: Map<string, Field>;
  sort: Search["sort"];
  onSort: (sort: Search["sort"]) => void;
}

export function SortChoice({ fields, sort, onSort }: Props) {
  return (
    <div className="row">
      <label className="row">
        Sort
        <select
          value={sort.field}
          onChange={(event) => {
            onSort({ ...sort, field: event.target.value });
          }}
        >
          {[...fields.values()].map((field) => (
            <option key={field.key} value={field.key}>
              {field.label}
            </option>
          ))}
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
