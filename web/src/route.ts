import { useSyncExternalStore } from "react";

/** Where the user is in the page. */
export type Route = { view: "list" } | { view: "home"; id: number };

const CHANGED = "boligradar:route";

export function parseRoute(path: string): Route {
  const home = /^\/homes\/(\d+)$/.exec(path);
  return home ? { view: "home", id: Number(home[1]) } : { view: "list" };
}

export const pathOf = (route: Route) => (route.view === "home" ? `/homes/${route.id}` : "/");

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
