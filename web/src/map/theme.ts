import { useSyncExternalStore } from "react";

export type Theme = "light" | "dark";

const query = () => window.matchMedia("(prefers-color-scheme: dark)");

/** The colours that the system asks for. The map must be told, because CSS does not reach into it. */
export const useTheme = (): Theme =>
  useSyncExternalStore(
    (listener) => {
      const watched = query();
      watched.addEventListener("change", listener);
      return () => {
        watched.removeEventListener("change", listener);
      };
    },
    () => (query().matches ? "dark" : "light"),
  );

const NAMES = ["land", "sea", "deep", "ink", "mute", "signal"] as const;
export type Colours = Record<(typeof NAMES)[number], string>;

/** The colours of the page, as plain values that a canvas understands. */
export function readColours(): Colours {
  const probe = document.body.appendChild(document.createElement("i"));
  const read = (name: string) => {
    probe.style.color = `var(--${name})`;
    return getComputedStyle(probe).color;
  };
  const colours = Object.fromEntries(NAMES.map((name) => [name, read(name)])) as Colours;
  probe.remove();
  return colours;
}
