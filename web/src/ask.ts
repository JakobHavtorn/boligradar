import { queryOptions, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useSyncExternalStore } from "react";

import { send, type Value } from "./api";
import type { Subject } from "./chats";

/** What is wrong with a part of an answer. */
export type Doubt =
  "no_such_quote" | "no_basis" | "unknown_number" | "no_such_home" | "no_such_photo" | "no_search";

export interface NamedHome {
  id: number;
  address: string;
  /** The search that the model looked in, in an answer about all searches. */
  search?: number | null;
}

/** Homes beside each other, with a value for each field. Null is unknown. */
export interface AnswerTable {
  fields: string[];
  rows: { home: NamedHome; values: (Value | null)[] }[];
}

/** Values of one home beside each other, as the model wrote them. The first cell of a row is its name. */
export interface Comparison {
  columns: string[];
  rows: string[][];
}

/** A part of an answer after the checks. */
export interface AnswerPart {
  /** What it is in the text of the answer. A sentence goes on in the paragraph or the item before it. */
  form: "paragraph" | "sentence" | "item" | "heading";
  text: string;
  /** Exactly as it stands in the source. */
  quote: string | null;
  source: string | null;
  /** What the model looked up for it. */
  tool: string | null;
  doubts: Doubt[];
  /** The numbers that nothing supports. */
  numbers: string[];
  /** A fact that the quote proves. The user can save it. */
  fact: { key: string; value: Value } | null;
  /** The photo that shows it, which is less certain than a text. */
  photo: { url: string; caption: string | null } | null;
  /** Those that the part is about, in an answer about all homes of a search. */
  homes: NamedHome[];
  /** The one whose text has the quote. */
  quoted_home: number | null;
  table: AnswerTable | null;
  comparison: Comparison | null;
}

/** A question and its answer, as far as it is there. */
export interface Exchange {
  question: string;
  at: string;
  is_private_open: boolean;
  state: "answering" | "done" | "stopped" | "failed";
  problem: string | null;
  looked_up: string[];
  parts: AnswerPart[];
  /** How many homes state a fact that the answer is about. */
  remarks: string[];
  question_for_agent: string | null;
  /** What the user can ask next. */
  follow_ups: string[];
  model: string | null;
  /** Whether the data that the answer rests on has changed since. */
  is_old: boolean;
}

export interface Asked {
  text: string;
  is_private_open: boolean;
}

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
  const onSettled = () => client.invalidateQueries({ queryKey: query.queryKey });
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
