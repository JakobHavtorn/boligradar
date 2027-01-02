import type { IfUnknown } from "../api";
import { texts } from "../texts";

interface Props {
  /** How many homes have no known value. */
  count: number;
  value: IfUnknown;
  onChange: (choice: IfUnknown) => void;
}

export function IfUnknownChoice({ count, value, onChange }: Props) {
  return (
    <label className="row">
      <small>{texts().editor.notKnown(count)}</small>
      <select
        value={value}
        onChange={(event) => {
          onChange(event.target.value as IfUnknown);
        }}
      >
        {Object.entries(texts().ifUnknown).map(([key, name]) => (
          <option key={key} value={key}>
            {name}
          </option>
        ))}
      </select>
    </label>
  );
}
