import { useSyncExternalStore } from "react";

/** Where the user is in the page. The address holds it, so a reload or a bookmark comes back to it. */
export type Route =
  | { view: "start" }
  | { view: "list"; search: number }
  | { view: "edit"; search: number }
  | { view: "home"; search: number; home: number };

const CHANGED = "boligradar:route";

export function parseRoute(path: string): Route {
  const [, search, rest, home] = /^\/searches\/(\d+)(?:\/(edit|homes\/(\d+)))?$/.exec(path) ?? [];
  if (search === undefined) return { view: "start" };
  if (home !== undefined) return { view: "home", search: Number(search), home: Number(home) };
  return { view: rest === "edit" ? "edit" : "list", search: Number(search) };
}

export function pathOf(route: Route): string {
  switch (route.view) {
    case "start":
      return "/";
    case "list":
      return `/searches/${route.search}`;
    case "edit":
      return `/searches/${route.search}/edit`;
    case "home":
      return `/searches/${route.search}/homes/${route.home}`;
  }
}

export function goTo(route: Route) {
  window.history.pushState(null, "", pathOf(route));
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

export const useRoute = () => parseRoute(useSyncExternalStore(subscribe, () => window.location.pathname));
