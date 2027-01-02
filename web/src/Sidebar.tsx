import { Star } from "lucide-react";
import { useState, type ReactNode } from "react";

import type { StoredSearch } from "./api";
import { BackupTime } from "./BackupNotice";
import { ChatPlaces } from "./ChatPlaces";
import { Edge } from "./Edge";
import { useShortcuts } from "./shortcuts";
import { SidebarItem } from "./SidebarItem";
import { useTags } from "./tags";
import type { Talk } from "./talks";
import { WindowBack } from "./WindowBack";
import { LanguageChoice } from "./LanguageChoice";
import { texts } from "./texts";

export interface SidebarProps {
  searches: StoredSearch[];
  /** The search of the page. */
  chosen: number | undefined;
  /** The ways to begin a search. */
  start: ReactNode;
  /** The buttons that open a window. */
  windows: ReactNode;
  onSearch: (search: StoredSearch) => void;
  /** Opens the favourites of the search of the page. */
  onFavourites: () => void;
}

interface Props extends SidebarProps {
  talks: Talk[];
  onTalk: (talk: Talk) => void;
  /** Asks about the homes of all searches. */
  onAskAll: () => void;
}

const KEY = "boligradar:sidebar";

/**
 * The ways to the searches, the conversations and the windows.
 * Collapsed, it shows icons, and the styles open it over the page on hover and on keyboard focus.
 * Kept open, it takes its width from the page.
 */
export function Sidebar({
  searches,
  chosen,
  start,
  windows,
  onSearch,
  onFavourites,
  talks,
  onTalk,
  onAskAll,
}: Props) {
  const [isKept, setIsKept] = useState(() => localStorage.getItem(KEY) === "kept");
  const favourite = useTags().favourite;
  const toggle = () => {
    localStorage.setItem(KEY, isKept ? "collapsed" : "kept");
    setIsKept(!isKept);
  };
  useShortcuts({ b: toggle });
  const said = texts().sidebar;
  return (
    <header className={isKept ? "sidebar kept" : "sidebar"} id="sidebar">
      <div className="sidebar-inside">
        <SidebarItem
          className="sidebar-title"
          /* The logo of the app in the place of its name; the label keeps the meaning of the press. */
          icon={<img src="/icon.svg" alt="" width="22" height="22" />}
          name="Boligradar"
          label={isKept ? said.collapse : said.keepOpen}
          title={isKept ? said.collapseKey : said.keepOpenKey}
          onClick={toggle}
        />
        <WindowBack />
        {searches.length > 0 && start}
        {searches.length > 0 && (
          <nav aria-label={said.searches}>
            <h2>{said.searches}</h2>
            {searches.map((one) => (
              <SidebarItem
                key={one.id}
                icon={<i className="tile">{one.search.name.trim().slice(0, 2)}</i>}
                name={one.search.name}
                isCurrent={one.id === chosen}
                onClick={() => {
                  onSearch(one);
                }}
              />
            ))}
          </nav>
        )}
        {favourite && searches.length > 0 && (
          <SidebarItem
            icon={<Star aria-hidden />}
            name={said.favourites(favourite.homes)}
            onClick={onFavourites}
          />
        )}
        <ChatPlaces
          talks={talks}
          search={chosen}
          onPress={onTalk}
          {...(searches.length > 1 && { onAskAll })}
        />
        <div className="sidebar-foot">
          {windows}
          <LanguageChoice />
          <BackupTime />
        </div>
      </div>
      <Edge name="sidebar" label={said.width} of="sidebar" side="right" least={180} normal={224} most={420} />
    </header>
  );
}
