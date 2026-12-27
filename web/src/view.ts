import { useState } from "react";

/** How the page shows the homes of a search. */
export type View = "map" | "table";

const KEY = "boligradar:view";

/** The view that the user chose last, on this computer. The map is the first one. */
export function useView(): [View, (view: View) => void] {
  const [view, setView] = useState<View>(() => (localStorage.getItem(KEY) === "table" ? "table" : "map"));
  return [
    view,
    (chosen) => {
      localStorage.setItem(KEY, chosen);
      setView(chosen);
    },
  ];
}
