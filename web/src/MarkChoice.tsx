import { useRef } from "react";

import { useShortcuts } from "./shortcuts";
import { useTags } from "./tags";
import { texts } from "./texts";

interface Props {
  /** The tag that the homes must have. Null shows all homes. */
  mark: number | null;
  onChange: (mark: number | null) => void;
}

/**
 * Chooses which homes show: all of them, the favourites, or the homes with one tag.
 * The chosen homes show also when a limit hides them or when they are gone, because the user chose them.
 * The key `o` moves the focus here, so that the arrows choose without the mouse.
 */
export function MarkChoice({ mark, onChange }: Props) {
  const tags = useTags();
  const select = useRef<HTMLSelectElement>(null);
  useShortcuts({ o: () => select.current?.focus() });
  const t = texts().marks;
  return (
    <label className="row">
      {t.show}
      <select
        ref={select}
        value={mark ?? ""}
        title={t.key}
        onChange={(event) => {
          const chosen = event.target.value;
          onChange(chosen === "" ? null : Number(chosen));
        }}
      >
        <option value="">{t.all}</option>
        {tags.all.map((tag) => (
          <option key={tag.id} value={tag.id}>
            {tag.is_favourite ? texts().marks.favourites : tag.name}
          </option>
        ))}
      </select>
    </label>
  );
}
