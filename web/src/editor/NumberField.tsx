import { useState, type KeyboardEvent } from "react";

import { formatNumber, parseNumber, shownUnit } from "../format";

interface Props {
  label: string;
  value: number | null;
  unit: string;
  step: number;
  /** What an empty field means, such as "No limit". Without it, the field cannot be empty. */
  emptyText?: string;
  /** Where the arrow keys start from in an empty field. */
  startAt?: number;
  /** The lowest number that makes sense. */
  least?: number;
  /** The highest number that makes sense. */
  most?: number;
  onChange: (value: number | null) => void;
}

/** A number that the user types, or steps with the arrow keys. Text that is not a number changes nothing. */
export function NumberField({
  label,
  value,
  unit,
  step,
  emptyText,
  startAt = 0,
  least = 0,
  most = Number.POSITIVE_INFINITY,
  onChange,
}: Props) {
  const shown = value === null ? "" : formatNumber(value, unit);
  const [typed, setTyped] = useState<string | null>(null);
  const decimals = !Number.isInteger(step);
  const text = typed ?? shown;
  const isEmpty = text.trim() === "";
  const parsed = isEmpty ? null : parseNumber(text, decimals);
  const isValid = isEmpty ? emptyText !== undefined : parsed !== null && parsed >= least && parsed <= most;

  const finish = () => {
    if (typed !== null && isValid && parsed !== value) onChange(parsed);
    setTyped(null);
  };
  const onKeyDown = (event: KeyboardEvent) => {
    const direction = { ArrowUp: 1, ArrowDown: -1 }[event.key];
    if (direction !== undefined) {
      const from = parsed ?? value;
      const by = direction * step * (event.shiftKey ? 10 : 1);
      setTyped(null);
      onChange(from === null ? startAt : Math.min(most, Math.max(least, round(from + by))));
    } else if (event.key === "Enter") finish();
    else if (event.key === "Escape" && typed !== null) setTyped(null);
    else return;
    event.preventDefault();
  };
  return (
    <span className="number-field">
      <input
        type="text"
        inputMode="decimal"
        aria-label={label}
        aria-invalid={!isValid}
        placeholder={emptyText}
        value={text}
        onFocus={(event) => {
          event.target.select();
        }}
        onChange={(event) => {
          setTyped(event.target.value);
        }}
        onBlur={finish}
        onKeyDown={onKeyDown}
      />
      {shownUnit(unit) && <span>{shownUnit(unit)}</span>}
    </span>
  );
}

/** Removes the noise of binary fractions, such as 4.1000000000000005. */
const round = (value: number) => Number(value.toFixed(6));
