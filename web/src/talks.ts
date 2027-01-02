import { useQueries, useQuery } from "@tanstack/react-query";
import { useEffect, useRef } from "react";

import { houseQuery, type House, type StoredSearch } from "./api";
import { conversationQuery, type Exchange } from "./ask";
import { keyOf, markSeen, type Chats, type Subject } from "./chats";
import { texts } from "./texts";

/** What a conversation is about, in words. */
export interface Topic {
  /** With the home that the first one turned out to be, if there is one. */
  current: Subject;
  /** The address of the home, or the name of the search. */
  name: string;
  /** What else tells it apart. */
  detail: string;
}

/** A conversation in the sidebar, with what happens in it. */
export interface Talk extends Topic {
  key: string;
  /** As it was when the conversation got its place. */
  subject: Subject;
  /** What the user typed and did not send. */
  draft: string;
  state: "answering" | "new" | "quiet";
  isOpen: boolean;
  isLoaded: boolean;
  last: Exchange | undefined;
}

/** A name needs no new answers while the server calculates or reads. */
const nameQuery = ({ search, home }: Subject) => ({
  ...houseQuery(search ?? 0, home ?? 0),
  enabled: search !== null && home !== null,
  staleTime: Infinity,
  refetchInterval: false as const,
});

function topicOf(subject: Subject, house: House | undefined, searches: StoredSearch[]): Topic {
  const said = texts().sidebar;
  if (subject.search === null) {
    return { current: subject, name: said.allSearches, detail: said.homesOfAll(searches.length) };
  }
  const search = searches.find(({ id }) => id === subject.search)?.search.name ?? "";
  if (subject.home === null) return { current: subject, name: search, detail: said.homesOfOne };
  if (!house) return { current: subject, name: said.thisHome, detail: said.inSearch(search) };
  return {
    current: { ...subject, home: house.id },
    name: house.street,
    detail: said.placeInSearch(`${house.postcode} ${house.city}`, search),
  };
}

export function useTopic(subject: Subject, searches: StoredSearch[]): Topic {
  const { data: house } = useQuery(nameQuery(subject));
  return topicOf(subject, house, searches);
}

/** All conversations in the sidebar. Each one continues, also when no box shows it. */
export function useTalks({ all, open }: Chats, searches: StoredSearch[]): Talk[] {
  // A conversation about all searches stays when a search is deleted.
  const chats = all.filter(({ search }) => search === null || searches.some(({ id }) => id === search));
  const houses = useQueries({ queries: chats.map(nameQuery) });
  const conversations = useQueries({ queries: chats.map(conversationQuery) });
  const talks = chats.map((chat, at): Talk => {
    const exchanges = conversations[at]?.data;
    const last = exchanges?.at(-1);
    const isUnseen = last !== undefined && chat.seen !== null && last.at !== chat.seen;
    const key = keyOf(chat);
    return {
      ...topicOf(chat, houses[at]?.data, searches),
      key,
      subject: chat,
      draft: chat.draft,
      state: last?.state === "answering" ? "answering" : isUnseen ? "new" : "quiet",
      isOpen: key === open,
      isLoaded: exchanges !== undefined,
      last,
    };
  });
  // The box shows an answer, so the user saw it. An answer from before the conversation got its place is not new.
  const at = talks.findIndex(
    ({ isOpen, isLoaded, state }, index) =>
      (isOpen && state === "new") || (isLoaded && chats[index]?.seen === null),
  );
  const [subject, talk] = [chats[at], talks[at]];
  const seen = talk?.state === "answering" ? "" : (talk?.last?.at ?? "");
  useEffect(() => {
    if (subject) markSeen(subject, seen);
  });
  return talks;
}

/**
 * Says each new answer once to a screen reader, when it is complete. Put the result on an empty live region.
 * It writes the text directly, because a new rendering of the page must not say it again.
 */
export function useSpokenAnswers(talks: Talk[]) {
  const region = useRef<HTMLDivElement>(null);
  /** The time of the last complete answer of each conversation, or `null` while there is none. */
  const known = useRef(new Map<string, string | null>());
  useEffect(() => {
    if (!region.current) return;
    for (const talk of talks) {
      if (!talk.isLoaded) continue;
      const complete = talk.last && talk.state !== "answering" ? talk.last.at : null;
      const before = known.current.get(talk.key);
      known.current.set(talk.key, complete);
      // What was there when the page opened is not new.
      if (before === undefined || before === complete) continue;
      region.current.textContent = talk.last && complete ? wordsOf(talk, talk.last) : "";
    }
  });
  return region;
}

function wordsOf({ name, isOpen }: Talk, { state, parts }: Exchange): string {
  const said = texts().chats.spoken;
  if (state === "stopped") return "";
  if (!isOpen) return said.waits(name);
  // The box shows a problem as an alert, which a screen reader hears already.
  return state === "failed" ? "" : said.about(name, parts.map((part) => part.text).join(" "));
}
