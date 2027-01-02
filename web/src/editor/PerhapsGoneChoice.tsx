import type { PerhapsGone } from "../api";
import { texts } from "../texts";

interface Props {
  value: PerhapsGone;
  onChange: (choice: PerhapsGone) => void;
}

/** What the search does with homes that the site of their seller no longer shows, while an index lists
 * them. The words of the choices are those of the choices for unknown values. */
export function PerhapsGoneChoice({ value, onChange }: Props) {
  return (
    <label className="row">
      <small>{texts().editor.limit.perhapsGone}</small>
      <select
        aria-label={texts().editor.limit.perhapsGone}
        value={value}
        onChange={(event) => {
          onChange(event.target.value as PerhapsGone);
        }}
      >
        {Object.entries(texts().perhapsGoneChoices).map(([key, name]) => (
          <option key={key} value={key}>
            {name}
          </option>
        ))}
      </select>
    </label>
  );
}
