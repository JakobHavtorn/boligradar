import { useMemo, useSyncExternalStore } from "react";

import type { GroupBy } from "./api";

/** Where the user is in the page. The address holds it, so a reload or a bookmark comes back to it. */
export type Route =
  | { view: "start" }
  /** With groups, the homes are in a table. `only` is the one group that shows all its homes. */
  | { view: "list"; search: number; groupBy?: GroupBy | null; only?: string | null; mark?: number | null }
  /** Only these homes of the search, such as those of an answer. */
  | { view: "list"; search: number; groupBy?: null; only?: null; homes: number[] }
  | { view: "edit"; search: number }
  | { view: "home"; search: number; home: number }
  /** Where a person says what the text and the photos state. */
  | { view: "label"; search: number; home: number }
  /** Groups beside each other. `null` leaves it to the page what to compare by. */
  | { view: "groups"; search: number; groupBy: GroupBy | null }
  | { view: "homes"; search: number; homes: number[] };

const CHANGED = "boligradar:route";

export const parseNumbers = (text: string | null): number[] =>
  (text ?? "")
    .split(",")
    .filter((part) => part.trim() !== "" && Number.isFinite(Number(part)))
    .map(Number);

/** `address` is the path with what follows the question mark. */
export function parseRoute(address: string): Route {
  const { pathname, searchParams } = new URL(address, "http://localhost");
  const [, id, rest, home, label] =
    /^\/searches\/(\d+)(?:\/(edit|compare|homes\/(\d+)(\/label)?))?$/.exec(pathname) ?? [];
  if (id === undefined) return { view: "start" };
  const search = Number(id);
  if (home !== undefined) return { view: label ? "label" : "home", search, home: Number(home) };
  if (rest === "edit") return { view: "edit", search };
  const by = searchParams.get("by");
  const groupBy = by === null ? null : { by, borders: parseNumbers(searchParams.get("borders")) };
  const homes = [...new Set(parseNumbers(searchParams.get("homes")))];
  const mark = parseNumbers(searchParams.get("mark"))[0] ?? null;
  if (rest === undefined) {
    if (homes.length > 0) return { view: "list", search, homes };
    return {
      view: "list",
      search,
      groupBy,
      only: searchParams.get("only"),
      ...(mark !== null && { mark }),
    };
  }
  if (!searchParams.has("homes")) return { view: "groups", search, groupBy };
  return { view: "homes", search, homes };
}

export function pathOf(route: Route): string {
  switch (route.view) {
    case "start":
      return "/";
    case "list":
      if ("homes" in route) return `/searches/${route.search}?homes=${route.homes.join(",")}`;
      return `/searches/${route.search}${queryOf(route.groupBy, route.only, route.mark)}`;
    case "edit":
      return `/searches/${route.search}/edit`;
    case "home":
      return `/searches/${route.search}/homes/${route.home}`;
    case "label":
      return `/searches/${route.search}/homes/${route.home}/label`;
    case "groups":
      return `/searches/${route.search}/compare${queryOf(route.groupBy)}`;
    case "homes":
      return `/searches/${route.search}/compare?homes=${route.homes.join(",")}`;
  }
}

function queryOf(
  groupBy: GroupBy | null = null,
  only: string | null = null,
  mark: number | null = null,
): string {
  const parts = [];
  if (groupBy) {
    parts.push(`by=${groupBy.by}`);
    if (groupBy.borders.length > 0) parts.push(`borders=${groupBy.borders.join(",")}`);
  }
  if (only !== null) parts.push(`only=${only}`);
  if (mark !== null) parts.push(`mark=${mark}`);
  return parts.length > 0 ? `?${parts.join("&")}` : "";
}

interface Going {
  /** The browser's back button then skips the view that the user leaves. */
  replaces?: boolean;
  /** The id of the part of the page to start at. */
  part?: string | undefined;
}

export function goTo(route: Route, { replaces = false, part }: Going = {}) {
  const address = pathOf(route) + (part ? `#${part}` : "");
  window.history[replaces ? "replaceState" : "pushState"](null, "", address);
  window.dispatchEvent(new Event(CHANGED));
}

function subscribe(listener: () => void) {
  window.addEventListener("popstate", listener);
  window.addEventListener(CHANGED, listener);
  return () => {
    window.removeEventListener("popstate", listener);
    window.removeEventListener(CHANGED, listener);
  };
}

export function useRoute(): Route {
  const address = useSyncExternalStore(subscribe, () => window.location.pathname + window.location.search);
  return useMemo(() => parseRoute(address), [address]);
}
