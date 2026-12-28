import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { send } from "./api";

/** What is wrong with a part of an answer. */
export type Doubt = "no_such_quote" | "no_basis" | "unknown_number";

/** A part of an answer after the checks. */
export interface AnswerPart {
  text: string;
  /** Exactly as it stands in the source. */
  quote: string | null;
  source: string | null;
  /** What the model looked up for it. */
  tool: string | null;
  doubts: Doubt[];
  /** The numbers that nothing supports. */
  numbers: string[];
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
  question_for_agent: string | null;
  model: string | null;
}

export interface Asked {
  text: string;
  is_private_open: boolean;
}

const ASKS_EVERY = 500;

/** The last question about a home. While the model answers, it asks again. */
export function useQuestion(search: number, home: number) {
  const client = useQueryClient();
  const path = `/api/searches/${search}/homes/${home}/question`;
  const key = ["question", search, home];
  const { data: exchange } = useQuery({
    queryKey: key,
    queryFn: () => send<Exchange | null>(path),
    refetchInterval: ({ state }) => (state.data?.state === "answering" ? ASKS_EVERY : false),
  });
  const onSettled = () => client.invalidateQueries({ queryKey: key });
  const ask = useMutation({ mutationFn: (asked: Asked) => send(path, "POST", asked), onSettled });
  const stop = useMutation({ mutationFn: () => send(path, "DELETE"), onSettled });
  return { exchange, ask, stop };
}

/** What each tool looks up, and the part of the page that shows the same. */
export const LOOKED_UP: Partial<Record<string, { name: string; section: string }>> = {
  home: { name: "All fields", section: "fields" },
  listing_texts: { name: "The listing text", section: "reading" },
  costs: { name: "The costs", section: "costs" },
  registers: { name: "Building, land, plans and risks", section: "surroundings" },
  distances: { name: "Places and trips", section: "near" },
  similar_homes: { name: "Similar homes", section: "similar" },
  household: { name: "Your search and notes", section: "notes" },
};
