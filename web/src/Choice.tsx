import { useRef, type KeyboardEvent, type ReactNode } from "react";

interface Props<T> {
  label: string;
  className?: string;
  options: { value: T; label: string; content: ReactNode; isFilled?: boolean }[];
  value: T | null;
  onChange: (value: T) => void;
}

/** A row of options with one choice. It is one stop for Tab, and the arrow keys change the choice. */
export function Choice<T>({ label, className = "", options, value, onChange }: Props<T>) {
  const row = useRef<HTMLSpanElement>(null);
  const chosen = options.findIndex((option) => option.value === value);
  const onKeyDown = (event: KeyboardEvent) => {
    const by = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1 }[event.key];
    if (by === undefined) return;
    event.preventDefault();
    const next = Math.min(options.length - 1, Math.max(0, chosen + by));
    const option = options[next];
    if (!option) return;
    onChange(option.value);
    row.current?.querySelectorAll("button")[next]?.focus();
  };
  return (
    <span ref={row} className={`choice ${className}`} role="radiogroup" aria-label={label}>
      {options.map((option, index) => (
        <button
          key={index}
          type="button" // so that a choice in a form does not send it
          role="radio"
          aria-checked={index === chosen}
          aria-label={option.label}
          title={option.label}
          tabIndex={index === Math.max(0, chosen) ? 0 : -1}
          className={option.isFilled ? "filled" : undefined}
          onClick={() => {
            onChange(option.value);
          }}
          onKeyDown={onKeyDown}
        >
          {option.content}
        </button>
      ))}
    </span>
  );
}
