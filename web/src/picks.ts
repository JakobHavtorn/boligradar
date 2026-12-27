import { useMemo, useSyncExternalStore } from "react";

import { parseNumbers } from "./route";

/** More columns than this do not fit beside each other. */
export const MOST_PICKS = 4;

/** The homes that the user picked to see beside each other, in the order of picking. */
export interface Picks {
  homes: number[];
  isFull: boolean;
  has: (home: number) => boolean;
  /** Picks a home, or takes it away again. When there is no place, it does nothing. */
  toggle: (home: number) => void;
  replace: (homes: number[]) => void;
}

const CHANGED = "boligradar:picks";
const keyOf = (search: number) => `boligradar:picks:${search}`;

export function storePicks(search: number, homes: number[]) {
  const text = homes.slice(0, MOST_PICKS).join(",");
  if (text === (localStorage.getItem(keyOf(search)) ?? "")) return;
  if (text) localStorage.setItem(keyOf(search), text);
  else localStorage.removeItem(keyOf(search));
  window.dispatchEvent(new Event(CHANGED));
}

function subscribe(listener: () => void) {
  window.addEventListener("storage", listener);
  window.addEventListener(CHANGED, listener);
  return () => {
    window.removeEventListener("storage", listener);
    window.removeEventListener(CHANGED, listener);
  };
}

/** The picks of one search. This computer keeps them, so they are still there after a reload. */
export function usePicks(search: number): Picks {
  const text = useSyncExternalStore(subscribe, () => localStorage.getItem(keyOf(search)));
  return useMemo(() => {
    const homes = parseNumbers(text);
    const isFull = homes.length >= MOST_PICKS;
    const has = (home: number) => homes.includes(home);
    const replace = (chosen: number[]) => {
      storePicks(search, chosen);
    };
    return {
      homes,
      isFull,
      has,
      replace,
      toggle: (home) => {
        if (has(home)) replace(homes.filter((one) => one !== home));
        else if (!isFull) replace([...homes, home]);
      },
    };
  }, [search, text]);
}
