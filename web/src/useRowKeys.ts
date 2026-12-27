import { useRef, useState, type KeyboardEvent } from "react";

import { useShortcuts } from "./shortcuts";

/**
 * Keyboard movement through a list of homes. One item is in the tab order, and the arrow keys move to the others.
 * `startAt` is the home that gets the focus first, such as the one the user comes back from or chose on the map.
 * `onCurrent` tells which home the focus moved to.
 */
export function useRowKeys<T extends HTMLElement>(
  ids: number[],
  startAt: number | null,
  onOpen: (id: number) => void,
  onCurrent?: (id: number) => void,
) {
  const [current, setCurrent] = useState(startAt);
  const [lastStart, setLastStart] = useState(startAt);
  if (startAt !== lastStart) {
    setLastStart(startAt);
    setCurrent(startAt);
  }
  const list = useRef<T>(null);
  const position = Math.max(0, current === null ? 0 : ids.indexOf(current));

  const isInside = () => list.current?.contains(document.activeElement) ?? false;
  const focus = (index: number) => {
    const item = list.current?.children[Math.max(0, Math.min(ids.length - 1, index))];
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
  });

  const itemProps = (id: number, index: number) => ({
    tabIndex: index === position ? 0 : -1,
    // The home that the user comes back to keeps its place.
    ref: (item: HTMLElement | null) => {
      if (id === startAt && !isInside() && document.activeElement === document.body) item?.focus();
    },
    onFocus: () => {
      setCurrent(id);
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
