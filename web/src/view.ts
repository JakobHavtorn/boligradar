import { useSyncExternalStore } from "react";

/** How the page shows the homes of a search. */
export type View = "map" | "table";

const KEY = "boligradar:view";
const CHANGED = "boligradar:view-changed";

const storedView = (): View => (localStorage.getItem(KEY) === "table" ? "table" : "map");

export function storeView(view: View) {
  localStorage.setItem(KEY, view);
  window.dispatchEvent(new Event(CHANGED));
}

function subscribe(listener: () => void) {
  window.addEventListener(CHANGED, listener);
  return () => {
    window.removeEventListener(CHANGED, listener);
  };
}

/** The view that the user chose last, on this computer. The map is the first one. */
export const useView = (): View => useSyncExternalStore(subscribe, storedView);
