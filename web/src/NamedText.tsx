import { Fragment } from "react";

import type { NamedHome } from "./ask";
import { HomeLink, type OpenHome } from "./HomeLink";

export const streetOf = (home: { address: string }) => home.address.split(",")[0] ?? home.address;

const escaped = (text: string) => text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

/** The text in pieces, where each street of a home stands alone. "Vej 7" is not found in "Vej 71". */
export function splitAtStreets(text: string, homes: NamedHome[]): { text: string; home?: NamedHome }[] {
  // Another home can have the same street in another town. The first one counts.
  const byStreet = new Map(homes.toReversed().map((home) => [streetOf(home), home]));
  if (byStreet.size === 0) return [{ text }];
  const streets = [...byStreet.keys()].sort((a, b) => b.length - a.length).map(escaped);
  return text
    .split(new RegExp(`(?<![\\p{L}\\d])(${streets.join("|")})(?![\\p{L}\\d])`, "u"))
    .filter(Boolean)
    .map((piece) => ({ text: piece, home: byStreet.get(piece) }));
}

interface Props {
  text: string;
  homes: NamedHome[];
  search: number;
  onOpen: OpenHome;
}

/** The text stays plain text. Only this code makes links, and only to homes that the answer is about. */
export const NamedText = ({ text, homes, search, onOpen }: Props) =>
  splitAtStreets(text, homes).map(({ text, home }, at) =>
    home ? (
      <HomeLink key={at} search={home.search ?? search} home={home.id} onOpen={onOpen}>
        {text}
      </HomeLink>
    ) : (
      <Fragment key={at}>{text}</Fragment>
    ),
  );
