import { useRef, useState, type KeyboardEvent } from "react";

import { useShortcuts } from "./shortcuts";

interface Options {
  ids: number[];
  /** The home that gets the focus first, such as the one the user comes back from or chose on the map. */
  startAt: number | null;
  onOpen: (id: number) => void;
  /** Tells which home the focus moved to. */
  onCurrent?: ((id: number) => void) | undefined;
  /** What a key does with the current home, such as x to pick it and f to star it. */
  actions?: Partial<Record<string, ((id: number) => void) | undefined>>;
}

/** A place in the list. The place decides when a home is in it twice. */
const startOf = (home: number | null) => ({ id: home ?? -1, index: -1 });

/**
 * Keyboard movement through a list of homes. One item is in the tab order, and the arrow keys move to the others.
 * Put `itemProps` on each item, in the order of `ids`. A home that is in two groups is in `ids` twice.
 */
export function useRowKeys<T extends HTMLElement>({
  ids,
  startAt,
  onOpen,
  onCurrent,
  actions = {},
}: Options) {
  const [current, setCurrent] = useState(startOf(startAt));
  const [lastStart, setLastStart] = useState(startAt);
  if (startAt !== lastStart) {
    setLastStart(startAt);
    setCurrent(startOf(startAt));
  }
  const list = useRef<T>(null);
  const found = ids[current.index] === current.id ? current.index : ids.indexOf(current.id);
  const position = Math.max(0, found);

  const isInside = () => list.current?.contains(document.activeElement) ?? false;
  const focus = (index: number) => {
    const item = list.current?.querySelectorAll("[data-row]")[Math.max(0, Math.min(ids.length - 1, index))];
    if (!(item instanceof HTMLElement)) return;
    item.focus();
    item.scrollIntoView({ block: "nearest" });
  };
  const step = (by: number) => {
    focus(isInside() ? position + by : position);
  };
  useShortcuts({
    g: () => {
      focus(position);
    },
    j: () => {
      step(1);
    },
    k: () => {
      step(-1);
    },
    ...Object.fromEntries(
      Object.entries(actions).map(([key, action]) => [
        key,
        () => {
          const id = ids[found];
          if (id !== undefined) action?.(id);
        },
      ]),
    ),
  });

  const itemProps = (id: number, index: number) => ({
    "data-row": true,
    tabIndex: index === position ? 0 : -1,
    // The home that the user comes back to keeps its place.
    ref: (item: HTMLElement | null) => {
      if (id === startAt && !isInside() && document.activeElement === document.body) item?.focus();
    },
    onFocus: () => {
      setCurrent({ id, index });
      onCurrent?.(id);
    },
    onClick: () => {
      onOpen(id);
    },
    onKeyDown: (event: KeyboardEvent) => {
      if (event.target !== event.currentTarget) return;
      if (event.key === "ArrowDown") step(1);
      else if (event.key === "ArrowUp") step(-1);
      else if (event.key === "Enter") onOpen(id);
      else return;
      event.preventDefault();
    },
  });
  return { list, itemProps };
}
