import { queryOptions, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useSyncExternalStore } from "react";

import { send } from "./api";
import type { Subject } from "./chats";
import type { ExchangeView, Part, QuestionBody, Table } from "./server";

export type { Comparison, Doubt, NamedHome } from "./server";

/** Homes beside each other, with a value for each field. Null is unknown. */
export type AnswerTable = Table;

/** A part of an answer after the checks. */
export type AnswerPart = Part;

/** A question and its answer, as far as it is there. */
export type Exchange = ExchangeView;

export type Asked = QuestionBody;

const ASKS_EVERY = 500;

const pathOf = ({ search, home }: Subject) =>
  search === null
    ? "/api/questions"
    : `/api/searches/${search}${home === null ? "" : `/homes/${home}`}/questions`;

/** The questions and answers of a conversation. While the model answers, it asks again. */
export const conversationQuery = (subject: Subject) =>
  queryOptions({
    queryKey: ["questions", subject.search, subject.home],
    queryFn: () => send<Exchange[]>(pathOf(subject)),
    refetchInterval: ({ state }) => (state.data?.at(-1)?.state === "answering" ? ASKS_EVERY : false),
  });

export function useConversation(subject: Subject) {
  const client = useQueryClient();
  const path = pathOf(subject);
  const query = conversationQuery(subject);
  const { data: exchanges = [], error } = useQuery(query);
  // A first load can still be on its way, from before the change. A refetch would wait for it, and not
  // replace it, so we cancel it first.
  const onSettled = async () => {
    await client.cancelQueries({ queryKey: query.queryKey });
    await client.invalidateQueries({ queryKey: query.queryKey });
  };
  const ask = useMutation({ mutationFn: (asked: Asked) => send(path, "POST", asked), onSettled });
  const stop = useMutation({ mutationFn: () => send(`${path}/current`, "DELETE"), onSettled });
  const forget = useMutation({ mutationFn: () => send(path, "DELETE"), onSettled });
  return { exchanges, error, ask, stop, forget };
}

/** What each tool looks up in all homes of a search, or of all searches. */
export const LOOKED_UP_IN_ALL: Partial<Record<string, string>> = {
  searches: "Your searches",
  find_homes: "The homes of this search",
  listing_texts: "The listing texts",
  home: "All fields of a home",
  household: "Your search",
};

/** What each tool looks up, its label in an answer, and the part of the page that shows the same. */
export const LOOKED_UP: Partial<Record<string, { name: string; label: string; section: string }>> = {
  home: { name: "All fields", label: "Fields", section: "the-home" },
  listing_texts: { name: "The listing text", label: "Listing", section: "proof" },
  photos: { name: "The photos", label: "Photo", section: "photos" },
  costs: { name: "The costs", label: "Costs", section: "costs" },
  documents: { name: "The documents", label: "Document", section: "documents" },
  registers: { name: "Building, land, plans and risks", label: "Registers", section: "risks" },
  distances: { name: "The neighbourhood", label: "Neighbourhood", section: "neighbourhood" },
  similar_homes: { name: "Similar homes", label: "Similar homes", section: "similar" },
  household: { name: "Your search and notes", label: "Your entries", section: "notes" },
};

const PRIVACY = "boligradar:ask-without-private";
const PRIVACY_CHANGED = "boligradar:privacy";

const listen = (onChange: () => void) => {
  window.addEventListener(PRIVACY_CHANGED, onChange);
  return () => {
    window.removeEventListener(PRIVACY_CHANGED, onChange);
  };
};

/** Whether the model may see the budget, places, wishes, notes and assessments. All parts of the page share it. */
export function usePrivacy(): [isOpen: boolean, setIsOpen: (isOpen: boolean) => void] {
  const isOpen = useSyncExternalStore(listen, () => localStorage.getItem(PRIVACY) === null);
  return [
    isOpen,
    (open) => {
      if (open) localStorage.removeItem(PRIVACY);
      else localStorage.setItem(PRIVACY, "1");
      window.dispatchEvent(new Event(PRIVACY_CHANGED));
    },
  ];
}
