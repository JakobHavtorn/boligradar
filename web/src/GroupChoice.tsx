import type { Field, GroupBy, Search } from "./api";
import { NumberField } from "./editor/NumberField";
import { FieldOptions } from "./FieldOptions";
import { leastOf } from "./format";
import { REGION, TAG } from "./groups";
import { texts } from "./texts";

const MOST_BORDERS = 3;

interface Props {
  label: string;
  search: Search;
  fields: Map<string, Field>;
  groupBy: GroupBy | null;
  /** The borders in use, also when the user has not chosen any. */
  borders: number[];
  /** Whether the user can choose no groups. */
  canBeNone?: boolean;
  onChange: (groupBy: GroupBy | null) => void;
}

/** What to group the homes by. For a number, also where one group ends and the next one starts. */
export function GroupChoice({ label, search, fields, groupBy, borders, canBeNone, onChange }: Props) {
  const said = texts().list.grouping;
  const field = groupBy ? fields.get(groupBy.by) : undefined;
  const isChosen = groupBy !== null && groupBy.borders.length > 0;
  const shown = isChosen ? groupBy.borders : borders;
  const places = [...shown, ...(shown.length < MOST_BORDERS ? [null] : [])];
  return (
    <div className="row group-choice">
      <label className="row">
        {label}
        <select
          value={groupBy?.by ?? ""}
          onChange={(event) => {
            const by = event.target.value;
            onChange(by ? { by, borders: [] } : null);
          }}
        >
          {canBeNone && <option value="">{said.nothing}</option>}
          {search.regions.length > 0 && <option value={REGION}>{said.region}</option>}
          <option value={TAG}>{texts().tags.tags}</option>
          <FieldOptions fields={[...fields.values()]} />
        </select>
      </label>
      {groupBy && field?.kind === "number" && (
        <span className="row" role="group" aria-label={said.bordersName}>
          {said.borders}
          {places.map((border, index) => (
            <NumberField
              key={index}
              label={said.border(index + 1)}
              value={border}
              unit={field.unit}
              step={field.step}
              least={leastOf(field)}
              emptyText={said.add}
              startAt={shown.at(-1) ?? field.low}
              onChange={(value) => {
                const changed = [...shown.toSpliced(index, 1), ...(value === null ? [] : [value])];
                onChange({ by: groupBy.by, borders: [...new Set(changed)].sort((a, b) => a - b) });
              }}
            />
          ))}
          {isChosen && (
            <button
              className="link"
              onClick={() => {
                onChange({ by: groupBy.by, borders: [] });
              }}
            >
              {said.round}
            </button>
          )}
        </span>
      )}
    </div>
  );
}
