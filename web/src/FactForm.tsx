import { useEffect, useRef, useState, type FormEvent } from "react";

import { useCorrection, type Field, type Value } from "./api";
import { formatValue } from "./format";

/** The button and the form with which the user corrects or rejects what a model read. */
export function FactForm({ home, field, value }: { home: number; field: Field; value: Value }) {
  const [isOpen, setIsOpen] = useState(false);
  const button = useRef<HTMLButtonElement>(null);
  const input = useRef<HTMLInputElement>(null);
  useEffect(() => {
    if (isOpen) input.current?.focus();
  }, [isOpen]);
  const { mutate, error } = useCorrection(home);
  const say = (own: Value | null) => {
    mutate({ fact: field.key, value: own });
    setIsOpen(false);
    button.current?.focus();
  };
  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const typed = String(new FormData(event.currentTarget).get("value") ?? "");
    if (typed) say(field.kind === "number" ? Number(typed) : typed);
  };
  const others = field.kind === "yes_no" ? [!value] : field.options.filter((one) => one !== value);
  return (
    <>
      <button
        ref={button}
        aria-expanded={isOpen}
        aria-label={`Correct ${field.label}`}
        onClick={() => {
          setIsOpen(!isOpen);
        }}
      >
        Correct
      </button>
      {isOpen && (
        <form className="row" aria-label={`Correct ${field.label}`} onSubmit={onSubmit}>
          {field.kind === "number" ? (
            <>
              <input
                name="value"
                type="number"
                min={0}
                required
                ref={input}
                aria-label={`The right value of ${field.label}`}
              />
              <button>Use this</button>
            </>
          ) : (
            others.map((one) => (
              <button
                key={String(one)}
                type="button"
                onClick={() => {
                  say(one);
                }}
              >
                {formatValue(field, one)}
              </button>
            ))
          )}
          <button
            type="button"
            onClick={() => {
              say(null);
            }}
          >
            Not true, and I do not know
          </button>
        </form>
      )}
      {error && <small role="alert">{error.message}</small>}
    </>
  );
}
