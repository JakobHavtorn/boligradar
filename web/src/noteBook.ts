import { skipToken, useQuery, useQueryClient } from "@tanstack/react-query";

import { useNotes, type House, type Notes } from "./api";
import { useDelayed } from "./useDelayed";

export interface NoteBook {
  notes: Notes;
  change: (changed: Partial<Notes>) => void;
  /** Puts questions on the list for the agent, without those that are there already. */
  addQuestions: (texts: string[]) => void;
  error: Error | null;
}

/**
 * The notes about a home. They are stored a moment after each change.
 * The page and a conversation can both change them, so what is not stored yet is in one place for both.
 */
export function useNoteBook(house: House): NoteBook {
  const client = useQueryClient();
  const key = ["notes", house.id];
  const { data: notes = house.notes } = useQuery<Notes>({ queryKey: key, queryFn: skipToken, gcTime: 0 });
  const { keep, store, error } = useNotes(house.id);
  const { later } = useDelayed();
  const change = (changed: Partial<Notes>) => {
    const all = { ...notes, ...changed };
    client.setQueryData(key, all);
    keep(all);
    later(house.id, () => {
      store(client.getQueryData<Notes>(key) ?? all);
    });
  };
  const addQuestions = (texts: string[]) => {
    change({ questions: [...notes.questions, ...newQuestions(texts, notes.questions)] });
  };
  return { notes, change, addQuestions, error };
}

const plain = (text: string) =>
  text
    .toLowerCase()
    .replace(/[^\p{L}\p{N}]+/gu, " ")
    .trim();

function newQuestions(texts: string[], known: Notes["questions"]): Notes["questions"] {
  const seen = new Set(known.map((one) => plain(one.text)));
  return texts.flatMap((text) => {
    if (seen.has(plain(text))) return [];
    seen.add(plain(text));
    return [{ text, is_answered: false }];
  });
}
