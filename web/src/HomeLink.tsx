import type { ReactNode } from "react";

import { pathOf } from "./route";

/** Opens the page of a home in a search, and goes to a part of it. */
export type OpenHome = (home: number, part?: string, search?: number) => void;

interface Props {
  search: number;
  home: number;
  /** The id of a part of the page. */
  part?: string;
  onOpen: OpenHome;
  children: ReactNode;
}

export function HomeLink({ search, home, part, onOpen, children }: Props) {
  return (
    <a
      href={pathOf({ view: "home", search, home }) + (part ? `#${part}` : "")}
      onClick={(event) => {
        if (event.metaKey || event.ctrlKey || event.shiftKey) return; // a new tab or window
        event.preventDefault();
        onOpen(home, part, search);
      }}
    >
      {children}
    </a>
  );
}
