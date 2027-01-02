import type { RedFlag } from "./api";
import { texts } from "./texts";

/** The warnings about a home as short marks. The reason shows on hover, and the page of the home explains it. */
export function RedFlagMarks({ flags }: { flags: RedFlag[] }) {
  if (flags.length === 0) return null;
  return (
    <span className="tags">
      {flags.map(({ key, label, reason }) => (
        <span key={key} className="red-flag" title={reason}>
          {label}
        </span>
      ))}
    </span>
  );
}

/** The same warnings with their reasons. */
export function RedFlagList({ flags }: { flags: RedFlag[] }) {
  if (flags.length === 0) return null;
  return (
    <ul className="red-flags" aria-label={texts().home.warnings}>
      {flags.map(({ key, label, reason }) => (
        <li key={key}>
          <b>{label.endsWith("?") ? label : `${label}.`}</b> {reason}
        </li>
      ))}
    </ul>
  );
}
