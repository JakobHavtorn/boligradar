import { useMemo, useSyncExternalStore } from "react";

/**
 * What a conversation is about: a home as a search sees it, or with `null` all homes of the search.
 * Without a search too, it is about the homes of all searches.
 */
export interface Subject {
  search: number | null;
  home: number | null;
}

/** What a page shows. It always belongs to a search. */
export interface PageSubject extends Subject {
  search: number;
}

export const ALL_SEARCHES: Subject = { search: null, home: null };

/** A conversation with a place in the sidebar. The server keeps the questions and the answers. */
export interface Chat extends Subject {
  /** What the user typed and did not send. */
  draft: string;
  /** The time of the newest question whose answer is not new. It is empty without one, and `null` until we know. */
  seen: string | null;
}

export interface Chats {
  /** In the order of the sidebar. */
  all: Chat[];
  /** The one in the box, or `null` when no box is open. */
  open: string | null;
  /** Whether it stands beside the page as a column, and not on the page as a box. */
  isColumn: boolean;
}

/** Where the window has room for a column beside the page, as in the styles. */
export const HAS_COLUMN = "(min-width: 1000px)";

const KEY = "boligradar:chats";
const CHANGED = "boligradar:chats";
const NONE: Chats = { all: [], open: null, isColumn: false };

export const keyOf = ({ search, home }: Subject) =>
  search === null ? "all" : home === null ? `${search}` : `${search}/${home}`;
export const isSame = (one: Subject, other: Subject) => keyOf(one) === keyOf(other);

const parse = (text: string | null): Chats => (text === null ? NONE : (JSON.parse(text) as Chats));

function change(changed: (chats: Chats) => Partial<Chats>) {
  const chats = parse(sessionStorage.getItem(KEY));
  sessionStorage.setItem(KEY, JSON.stringify({ ...chats, ...changed(chats) }));
  window.dispatchEvent(new Event(CHANGED));
}

const changeOne = (subject: Subject, changes: Partial<Chat>) => {
  change(({ all }) => ({ all: all.map((one) => (isSame(one, subject) ? { ...one, ...changes } : one)) }));
};

/** Opens the box with this conversation. A new one gets the last place. */
export function openChat({ search, home }: Subject) {
  const subject = { search, home };
  change(({ all }) => ({
    open: keyOf(subject),
    all: all.some((one) => isSame(one, subject)) ? all : [...all, { ...subject, draft: "", seen: null }],
  }));
}

/** Closes the box. The conversation keeps its place in the sidebar. */
export function makeSmall() {
  change(() => ({ open: null }));
}

/** Takes a conversation out of the sidebar. The server keeps it. */
export function closeChat(subject: Subject) {
  change(({ all, open }) => ({
    all: all.filter((one) => !isSame(one, subject)),
    open: open === keyOf(subject) ? null : open,
  }));
}

/** For a search that is gone, with its conversations. */
export function closeChatsOf(search: number) {
  for (const one of parse(sessionStorage.getItem(KEY)).all) if (one.search === search) closeChat(one);
}

export function setColumn(isColumn: boolean) {
  change(() => ({ isColumn }));
}

export function writeDraft(subject: Subject, draft: string) {
  changeOne(subject, { draft });
}

export function markSeen(subject: Subject, at: string) {
  changeOne(subject, { seen: at });
}

function subscribe(listener: () => void) {
  window.addEventListener(CHANGED, listener);
  return () => {
    window.removeEventListener(CHANGED, listener);
  };
}

/**
 * The conversations in the sidebar. They come back after a reload.
 * Each tab of the browser has its own, so that one tab never changes what another one asks about.
 */
export function useChats(): Chats {
  const text = useSyncExternalStore(subscribe, () => sessionStorage.getItem(KEY));
  return useMemo(() => parse(text), [text]);
}
