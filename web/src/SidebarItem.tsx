import type { ReactNode } from "react";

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
