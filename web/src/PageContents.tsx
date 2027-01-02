import { useEffect, useRef, type ReactNode } from "react";

import { texts } from "./texts";

export interface PagePart {
  id: string;
  /** The heading of the part, and its name in the list of contents. */
  name: string;
  /** The answer of the part in a few words. */
  short: ReactNode;
  body: ReactNode;
}

/** The parts of a page, with a list of contents beside them that marks everything the window shows. */
export function PageParts({ head, parts }: { head: ReactNode; parts: PagePart[] }) {
  const contents = useRef<HTMLElement>(null);
  const body = useRef<HTMLDivElement>(null);
  useEffect(() => {
    showPart(window.location.hash.slice(1));
  }, []);
  useEffect(() => {
    if (!contents.current || !body.current) return;
    return markWhatIsShown(contents.current, body.current);
  }, []);
  return (
    <div className="with-contents">
      <nav className="contents" aria-label={texts().home.partsOfPage} ref={contents}>
        {parts.map(({ id, name, short }) => (
          <a key={id} href={`#${id}`}>
            <b>{name}</b>
            <small>{short}</small>
          </a>
        ))}
      </nav>
      <div className="stacked" ref={body}>
        {head}
        {parts.map(({ id, name, body: content }) => (
          <section key={id} className="page-part" aria-labelledby={id}>
            <h2 id={id}>{name}</h2>
            {content}
          </section>
        ))}
      </div>
    </div>
  );
}

/** Scrolls to a part of the page, or to a section of one. What is folded around it opens, as with a link. */
export function showPart(id: string) {
  const part = document.getElementById(id);
  for (let fold = part?.closest("details"); fold; fold = fold.parentElement?.closest("details"))
    fold.open = true;
  part?.scrollIntoView();
}

/**
 * Keeps the marks in the list of contents up to date while the page scrolls or grows.
 * It sets styles directly, because a new rendering for each step of a scroll would be slow.
 * The mark covers as much of a name as the window shows of its part, so it glides from one name to the next.
 */
function markWhatIsShown(contents: HTMLElement, body: HTMLElement): () => void {
  let frame = 0;
  const update = () => {
    frame = 0;
    let isFirst = true;
    for (const link of contents.querySelectorAll("a")) {
      const part = document.getElementById(link.hash.slice(1))?.closest(".page-part");
      const [from, to] = part ? shownOf(part.getBoundingClientRect()) : [0, 0];
      const isShown = to > from;
      link.style.setProperty("--from", String(from));
      link.style.setProperty("--to", String(isShown ? to : from));
      link.classList.toggle("shown", isShown);
      // A screen reader hears one place only: the first part in the window.
      if (isShown && isFirst) {
        if (!link.hasAttribute("aria-current")) bringIntoRow(contents, link);
        link.setAttribute("aria-current", "location");
      } else link.removeAttribute("aria-current");
      isFirst &&= !isShown;
    }
  };
  const plan = () => {
    frame ||= requestAnimationFrame(update);
  };
  const size = new ResizeObserver(plan);
  size.observe(body);
  window.addEventListener("scroll", plan, { passive: true });
  window.addEventListener("resize", plan);
  plan();
  return () => {
    cancelAnimationFrame(frame);
    size.disconnect();
    window.removeEventListener("scroll", plan);
    window.removeEventListener("resize", plan);
  };
}

/** Which share of a box the window shows, as where it starts and ends from 0 to 1. */
function shownOf({ top, height }: DOMRect): [from: number, to: number] {
  if (height === 0) return [0, 0];
  const share = (y: number) => Math.min(1, Math.max(0, (y - top) / height));
  return [share(0), share(window.innerHeight)];
}

/** In a narrow window, the names stand in one row that scrolls sideways. */
function bringIntoRow(row: HTMLElement, link: HTMLElement) {
  if (row.scrollWidth <= row.clientWidth) return;
  row.scrollTo({ left: link.offsetLeft - row.offsetLeft - 8 });
}
