import type { RedFlag } from "./api";
import { texts, write } from "./texts";

/** The warnings about a home as short marks. The reason shows on hover, and the page of the home explains it. */
export function RedFlagMarks({ flags }: { flags: RedFlag[] }) {
  if (flags.length === 0) return null;
  return (
    <span className="tags">
      {flags.map(({ key, label, reason }) => (
        <span key={key} className="red-flag" title={reason.map(write).join(" ")}>
          {write(label)}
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
          <b>{write(label).endsWith("?") ? write(label) : `${write(label)}.`}</b>{" "}
          {reason.map(write).join(" ")}
        </li>
      ))}
    </ul>
  );
}
