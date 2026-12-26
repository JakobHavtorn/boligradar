import type { IfUnknown } from "../api";
import { IF_UNKNOWN_NAMES } from "../format";

interface Props {
  /** How many homes have no known value. */
  count: number;
  value: IfUnknown;
  onChange: (choice: IfUnknown) => void;
}

export function IfUnknownChoice({ count, value, onChange }: Props) {
  return (
    <label className="row">
      <small>{count} not known:</small>
      <select
        value={value}
        onChange={(event) => {
          onChange(event.target.value as IfUnknown);
        }}
      >
        {Object.entries(IF_UNKNOWN_NAMES).map(([key, name]) => (
          <option key={key} value={key}>
            {name}
          </option>
        ))}
      </select>
    </label>
  );
}
