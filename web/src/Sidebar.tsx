import { PanelLeft, PanelLeftClose } from "lucide-react";
import { useState, type ReactNode } from "react";

import type { StoredSearch } from "./api";
import { BackupTime } from "./BackupNotice";
import { ChatPlaces } from "./ChatPlaces";
import { Edge } from "./Edge";
import { useShortcuts } from "./shortcuts";
import type { Talk } from "./talks";

export interface SidebarProps {
  searches: StoredSearch[];
  /** The search of the page. */
  chosen: number | undefined;
  /** The ways to begin a search. */
  start: ReactNode;
  /** The buttons that open a window. */
  windows: ReactNode;
  onSearch: (search: StoredSearch) => void;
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
export function Sidebar({ searches, chosen, start, windows, onSearch, talks, onTalk, onAskAll }: Props) {
  const [isKept, setIsKept] = useState(() => localStorage.getItem(KEY) === "kept");
  const toggle = () => {
    localStorage.setItem(KEY, isKept ? "collapsed" : "kept");
    setIsKept(!isKept);
  };
  useShortcuts({ b: toggle });
  return (
    <header className={isKept ? "sidebar kept" : "sidebar"} id="sidebar">
      <div className="sidebar-inside">
        <SidebarItem
          className="sidebar-title"
          icon={isKept ? <PanelLeftClose /> : <PanelLeft />}
          name="Boligradar"
          label={isKept ? "Collapse the sidebar" : "Keep the sidebar open"}
          title={isKept ? "Collapse the sidebar (b)" : "Keep the sidebar open (b)"}
          onClick={toggle}
        />
        {searches.length > 0 && start}
        {searches.length > 0 && (
          <nav aria-label="Searches">
            <h2>Searches</h2>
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
        <ChatPlaces
          talks={talks}
          search={chosen}
          onPress={onTalk}
          {...(searches.length > 1 && { onAskAll })}
        />
        <div className="sidebar-foot">
          {windows}
          <BackupTime />
        </div>
      </div>
      <Edge
        name="sidebar"
        label="Width of the sidebar"
        of="sidebar"
        side="right"
        least={180}
        normal={224}
        most={420}
      />
    </header>
  );
}

interface ItemProps {
  icon: ReactNode;
  name: string;
  /** For a screen reader, when the name does not say what a press does. */
  label?: string;
  title?: string;
  className?: string;
  /** Whether the page shows it. */
  isCurrent?: boolean;
  /** Whether what it opens is open. */
  isOpen?: boolean;
  onClick: () => void;
}

/** A button of the sidebar. Its icon stays at the same place when the sidebar opens. */
export function SidebarItem({
  icon,
  name,
  label,
  title = name,
  className,
  isCurrent,
  isOpen,
  onClick,
}: ItemProps) {
  return (
    <button
      className={className ? `sidebar-item ${className}` : "sidebar-item"}
      aria-label={label}
      aria-current={isCurrent}
      aria-expanded={isOpen}
      title={title}
      onClick={onClick}
    >
      <span className="sidebar-icon" aria-hidden="true">
        {icon}
      </span>
      <span className="sidebar-name">{name}</span>
    </button>
  );
}
