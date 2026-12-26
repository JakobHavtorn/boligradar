import type { ReactNode } from "react";

interface Props {
  label: string;
  children: ReactNode;
  onAdd: (key: string) => void;
}

/** A menu that adds what the user chooses. It returns to its label after each choice. */
export function AddMenu({ label, children, onAdd }: Props) {
  return (
    <select
      aria-label={label}
      value=""
      onChange={(event) => {
        onAdd(event.target.value);
      }}
    >
      <option value="" disabled hidden>
        {label}…
      </option>
      {children}
    </select>
  );
}
