import { useId, useLayoutEffect, useRef, useState, type KeyboardEvent } from "react";

import type { Evaluation, Field, Group } from "../api";
import { keepInside } from "../Help";
import { compareText, formatList } from "../format";
import { useEscapeInside } from "../shortcuts";
import { texts, write } from "../texts";
import { groupNames } from "../wishes";

/** How many homes of the search have a known value of a field. */
export interface Known {
  known: number;
  /** The homes that the field can hold a value for. Homes that it does not apply to are not in it. */
  of: number;
  notApplicable: number;
}

/**
 * Reads from the answer of the API how many homes of the search have a known value of each field.
 * A field that the answer does not know has no count.
 */
export const countsOf =
  (distributions: Evaluation["distributions"] | undefined): ((field: string) => Known | undefined) =>
  (field) => {
    const one = distributions?.[field];
    if (!one) return undefined;
    const known = one.counts.reduce((total, count) => total + count, 0);
    return { known, of: known + one.unknown, notApplicable: one.not_applicable };
  };

interface Props {
  label: string;
  /** Every field that the search can use, by key. */
  fields: Map<string, Field>;
  /** The keys that the search already has, which the list does not offer. */
  added: Iterable<string>;
  /** How many homes of the search have a known value, by key of the field. */
  known: (field: string) => Known | undefined;
  onAdd: (field: Field) => void;
}

/**
 * Adds a field to the search. The button opens a small searchable list of the fields by group, with one line
 * of help under each name; the rest of the help and the known homes stand under the list, and follow what the
 * mouse hovers or the arrow keys mark. Arrows move, Enter adds, Escape closes. Closed, it is a button again.
 */
export function FieldPicker({ label, fields, added, known, onAdd }: Props) {
  const said = texts().editor.picker;
  const whole = useRef<HTMLSpanElement>(null);
  const panel = useRef<HTMLSpanElement>(null);
  const input = useRef<HTMLInputElement>(null);
  const opener = useRef<HTMLButtonElement>(null);
  const [isOpen, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [at, setAt] = useState(0);
  const id = useId();
  const listId = `${id}-list`;
  const detailsId = `${id}-details`;
  const optionId = (key: string) => `${id}-${key}`;
  useEscapeInside(panel, () => {
    setOpen(false);
    opener.current?.focus();
  });

  const taken = new Set(added);
  const words = query.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const isMatched = (field: Field) => {
    const text = `${write(field.label)} ${field.help.map(write).join(" ")}`.toLowerCase();
    return words.every((word) => text.includes(word));
  };
  const groups = (Object.keys(groupNames()) as Group[])
    .map((group) => ({
      group,
      options: [...fields.values()]
        .filter((field) => field.group === group && !taken.has(field.key) && isMatched(field))
        .sort((one, other) => compareText(write(one.label), write(other.label))),
    }))
    .filter((one) => one.options.length > 0);
  const shown = groups.flatMap((one) => one.options);
  const current = shown.at(Math.min(at, shown.length - 1));

  useLayoutEffect(() => {
    if (!isOpen) return;
    input.current?.focus();
    keepInside(panel.current);
    const closeOutside = ({ target }: Event) => {
      if (target instanceof Node && !whole.current?.contains(target)) setOpen(false);
    };
    document.addEventListener("pointerdown", closeOutside);
    document.addEventListener("focusin", closeOutside);
    return () => {
      document.removeEventListener("pointerdown", closeOutside);
      document.removeEventListener("focusin", closeOutside);
    };
  }, [isOpen]);
  useLayoutEffect(() => {
    if (current) document.getElementById(`${id}-${current.key}`)?.scrollIntoView({ block: "nearest" });
  }, [at, current, id]);

  const add = (field: Field) => {
    setOpen(false);
    setQuery("");
    onAdd(field);
  };
  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      setAt((before) =>
        Math.min(shown.length - 1, Math.max(0, before + (event.key === "ArrowDown" ? 1 : -1))),
      );
    } else if (event.key === "Home" || event.key === "End") {
      event.preventDefault();
      setAt(event.key === "Home" ? 0 : Math.max(0, shown.length - 1));
    } else if (event.key === "Enter" && current) {
      event.preventDefault();
      add(current);
    }
  };
  return (
    <span className="field-picker" ref={whole}>
      <button
        ref={opener}
        type="button"
        aria-haspopup="listbox"
        aria-expanded={isOpen}
        onClick={() => {
          setOpen(true);
          setQuery("");
          setAt(0);
        }}
      >
        {label}…
      </button>
      {isOpen && (
        <span className="field-picker-panel" ref={panel}>
          <input
            ref={input}
            type="text"
            role="combobox"
            aria-label={label}
            aria-expanded="true"
            aria-controls={listId}
            aria-autocomplete="list"
            aria-activedescendant={current ? optionId(current.key) : undefined}
            placeholder={said.search}
            value={query}
            onChange={(event) => {
              setQuery(event.target.value);
              setAt(0);
            }}
            onKeyDown={onKeyDown}
          />
          <ul role="listbox" id={listId} aria-label={label} className="picker-list">
            {groups.map(({ group, options }) => (
              <li role="group" aria-label={groupNames()[group]} key={group}>
                <div className="picker-group">{groupNames()[group]}</div>
                <ul className="picker-options">
                  {options.map((field) => {
                    const count = known(field.key);
                    const isAt = field.key === current?.key;
                    return (
                      // The keys of the open list go to the input above, which marks the option that they move to.
                      // eslint-disable-next-line jsx-a11y/click-events-have-key-events
                      <li
                        role="option"
                        id={optionId(field.key)}
                        key={field.key}
                        aria-selected={isAt}
                        aria-describedby={detailsId}
                        aria-label={nameOf(field, count, said.known)}
                        className={isAt ? "is-at" : undefined}
                        onMouseEnter={() => {
                          setAt(shown.indexOf(field));
                        }}
                        onClick={() => {
                          add(field);
                        }}
                      >
                        <span className="picker-line">
                          <b>{write(field.label)}</b>
                          {count && (
                            <span className="picker-known" title={said.known(count.known, count.of)}>
                              {count.known}/{count.of}
                            </span>
                          )}
                        </span>
                        <small>{write(field.help.at(0) ?? field.label)}</small>
                      </li>
                    );
                  })}
                </ul>
              </li>
            ))}
            {shown.length === 0 && <li className="picker-none">{said.none}</li>}
          </ul>
          <small className="picker-details" id={detailsId}>
            {detailsOf(current, fields, known, said)}
          </small>
        </span>
      )}
    </span>
  );
}

/** The full help of a field as the reader hears it: name, what it measures, and the known homes. */
function nameOf(field: Field, count: Known | undefined, known: (count: number, of: number) => string) {
  const sentences = [write(field.label), write(field.help.at(0) ?? field.label)];
  if (count) sentences.push(`${known(count.known, count.of)}.`);
  return sentences.map((one) => (one.endsWith(".") ? one : `${one}.`)).join(" ");
}

/** The rest of the help of a field: its source, whether it is an estimate, what it needs, and what it skips. */
function detailsOf(
  field: Field | undefined,
  fields: Map<string, Field>,
  known: (field: string) => Known | undefined,
  said: ReturnType<typeof texts>["editor"]["picker"],
) {
  if (!field) return "";
  const needs = field.needs
    .map((key) => fields.get(key))
    .filter((one): one is Field => Boolean(one))
    .map((one) => write(one.label));
  const count = known(field.key);
  return [
    ...field.help.slice(1).map(write),
    needs.length > 0 && said.needs(formatList(needs)),
    count && count.notApplicable > 0 && said.notApplicable(count.notApplicable),
  ]
    .filter(Boolean)
    .join(" ");
}
