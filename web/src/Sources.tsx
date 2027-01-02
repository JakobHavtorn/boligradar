import { useId, useLayoutEffect, useRef, useState, type ReactNode } from "react";

import type { AnswerPart } from "./ask";
import { keepInside } from "./Help";
import { texts } from "./texts";

/** What a part of an answer rests on. */
export interface Source {
  /** The same for two parts that rest on the same thing. */
  key: string;
  /** One or two words, such as "Listing". */
  label: string;
  /** Such as "The text of danbolig", with a link. */
  name: ReactNode;
}

export type SourceOf = (part: AnswerPart) => Source | null;

/** The source of each part of a statement. Parts beside each other that rest on the same thing share the last. */
export function sourcesOf(statement: AnswerPart[], sourceOf: SourceOf): (Source | null)[] {
  const sources = statement.map(sourceOf);
  return sources.map((source, at) => {
    const next = sources[at + 1];
    const isShared = next?.key === source?.key && statement[at + 1]?.quote === statement[at]?.quote;
    return next && isShared ? null : source;
  });
}

/** The name of a source at the end of a statement. A press opens the quote and the link. */
export function SourceLabel({ source, quote }: { source: Source; quote: string | null }) {
  const id = useId();
  const whole = useRef<HTMLSpanElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  const box = useRef<HTMLSpanElement>(null);
  const [isOpen, setIsOpen] = useState(false);
  useLayoutEffect(() => {
    if (!isOpen) return;
    keepInside(box.current);
    const closeOutside = ({ target }: Event) => {
      if (target instanceof Node && !whole.current?.contains(target)) setIsOpen(false);
    };
    const closeByKey = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      event.preventDefault(); // Escape also closes the box around it, and leaves the page.
      event.stopPropagation();
      setIsOpen(false);
      button.current?.focus();
    };
    const area = whole.current;
    document.addEventListener("pointerdown", closeOutside);
    document.addEventListener("focusin", closeOutside);
    area?.addEventListener("keydown", closeByKey);
    return () => {
      document.removeEventListener("pointerdown", closeOutside);
      document.removeEventListener("focusin", closeOutside);
      area?.removeEventListener("keydown", closeByKey);
    };
  }, [isOpen]);
  return (
    <span className="source" ref={whole}>
      <button
        ref={button}
        aria-label={texts().home.chat.sourceLabel(source.label)}
        aria-expanded={isOpen}
        aria-controls={id}
        onClick={() => {
          setIsOpen(!isOpen);
        }}
      >
        {source.label}
      </button>
      {isOpen && (
        <span className="source-box" id={id} ref={box}>
          {quote && (
            <q lang="da" className="evidence">
              {quote}
            </q>
          )}
          <small>{source.name}</small>
        </span>
      )}
    </span>
  );
}
