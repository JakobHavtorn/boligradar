import { useEffect, useRef, useState, type ReactNode } from "react";

import { useEscapeInside } from "./shortcuts";
import type { Talk } from "./talks";

const [PLACE, MENU] = [126, 140]; // the least width of each, with the gap beside it, as in the styles

interface Props {
  talks: Talk[];
  /** The search of the page. A conversation of another one says so. */
  search: number;
  onPress: (talk: Talk) => void;
}

/** The open conversations. Those that do not fit are in a menu, and the one in the box always has a place. */
export function ChatPlaces({ talks, search, onPress }: Props) {
  const list = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(Infinity);
  useEffect(() => {
    if (!list.current) return;
    const size = new ResizeObserver(([entry]) => {
      if (entry) setWidth(entry.contentRect.width);
    });
    size.observe(list.current);
    return () => {
      size.disconnect();
    };
  }, []);
  const fits = talks.length * PLACE <= width;
  const count = fits ? talks.length : Math.max(0, Math.floor((width - MENU) / PLACE));
  const last = talks.toSorted((one, other) => Number(one.isOpen) - Number(other.isOpen));
  const shown = new Set(last.slice(last.length - count));
  const place = (talk: Talk) => (
    <Place key={talk.key} talk={talk} isElsewhere={talk.subject.search !== search} onPress={onPress} />
  );
  return (
    <div className="places" ref={list} role="group" aria-label="Conversations">
      {!fits && <Menu talks={talks.filter((talk) => !shown.has(talk))} place={place} />}
      {talks.filter((talk) => shown.has(talk)).map(place)}
    </div>
  );
}

interface PlaceProps {
  talk: Talk;
  isElsewhere: boolean;
  onPress: (talk: Talk) => void;
}

function Place({ talk, isElsewhere, onPress }: PlaceProps) {
  const { name, detail, state, isOpen } = talk;
  return (
    <button
      className="place"
      aria-expanded={isOpen}
      title={`${name}. ${detail}`}
      onClick={() => {
        onPress(talk);
      }}
    >
      <Sign state={state} />
      <span className="place-name">
        {isElsewhere && talk.subject.home !== null ? `${name}, ${detail}` : name}
      </span>
      <SignText state={state} />
    </button>
  );
}

const Sign = ({ state }: Pick<Talk, "state">) => state !== "quiet" && <i className={`talk-sign ${state}`} />;

const SignText = ({ state }: Pick<Talk, "state">) =>
  state !== "quiet" && (
    <span className="visually-hidden">{state === "new" ? ", new answer" : ", the model answers"}</span>
  );

function Menu({ talks, place }: { talks: Talk[]; place: (talk: Talk) => ReactNode }) {
  const menu = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  const [isOpen, setIsOpen] = useState(false);
  useEscapeInside(menu, () => {
    setIsOpen(false);
    button.current?.focus();
  });
  useEffect(() => {
    if (!isOpen) return;
    const closeOutside = ({ target }: Event) => {
      if (target instanceof Node && !menu.current?.contains(target)) setIsOpen(false);
    };
    document.addEventListener("pointerdown", closeOutside);
    document.addEventListener("focusin", closeOutside);
    return () => {
      document.removeEventListener("pointerdown", closeOutside);
      document.removeEventListener("focusin", closeOutside);
    };
  }, [isOpen]);
  const state =
    (["new", "answering"] as const).find((one) => talks.some((talk) => talk.state === one)) ?? "quiet";
  return (
    <div className="more-places" ref={menu}>
      <button
        ref={button}
        aria-expanded={isOpen}
        onClick={() => {
          setIsOpen(!isOpen);
        }}
      >
        <Sign state={state} />
        {talks.length} more
        <SignText state={state} />
      </button>
      {isOpen && <div className="more-list">{talks.map(place)}</div>}
    </div>
  );
}
