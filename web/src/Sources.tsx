import { useId, useRef, type ReactNode } from "react";

import type { AnswerPart } from "./ask";

/** What a part of an answer rests on. */
export interface Source {
  /** The same for two parts that rest on the same thing. */
  key: string;
  /** Such as "The text of danbolig", with a link. */
  name: ReactNode;
}

interface Numbered extends Source {
  quote: string | null;
}

export type SourceOf = (part: AnswerPart) => Source | null;

/** The different sources of an answer in their order, and the place of each part among them. */
function numberSources(parts: AnswerPart[], sourceOf: SourceOf) {
  const sources: Numbered[] = [];
  const places = parts.map((part) => {
    const source = sourceOf(part);
    if (!source) return null;
    const at = sources.findIndex((one) => one.key === source.key && one.quote === part.quote);
    return at < 0 ? sources.push({ ...source, quote: part.quote }) - 1 : at;
  });
  return { sources, places };
}

/** A small number behind each part, and one list below the answer that says what the numbers stand for. */
export function useSources(parts: AnswerPart[], sourceOf: SourceOf) {
  const id = useId();
  const list = useRef<HTMLDetailsElement>(null);
  const { sources, places } = numberSources(parts, sourceOf);
  const markOf = (at: number) => {
    const place = places[at];
    if (place === null || place === undefined) return null;
    return (
      <button
        className="source-mark"
        aria-label={`Source ${place + 1}`}
        title={sources[place]?.quote ?? undefined}
        onClick={() => {
          if (list.current) list.current.open = true;
          document.getElementById(`${id}-${place}`)?.focus();
        }}
      >
        {place + 1}
      </button>
    );
  };
  const shown = sources.length > 0 && (
    <details className="sources" ref={list}>
      <summary>{sources.length === 1 ? "1 source" : `${sources.length} sources`}</summary>
      <ol>
        {sources.map(({ key, name, quote }, at) => (
          <li key={`${key} ${quote}`} id={`${id}-${at}`} tabIndex={-1}>
            {quote && (
              <q lang="da" className="evidence">
                {quote}
              </q>
            )}
            <small>{name}</small>
          </li>
        ))}
      </ol>
    </details>
  );
  return { markOf, list: shown };
}
