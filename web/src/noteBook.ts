import { useState } from "react";

import { useNotes, type House, type Notes } from "./api";
import { useDelayed } from "./useDelayed";

export interface NoteBook {
  notes: Notes;
  change: (changed: Partial<Notes>) => void;
  /** Puts questions on the list for the agent, without those that are there already. */
  addQuestions: (texts: string[]) => void;
  error: Error | null;
}

/** The notes about a home. They are stored a moment after each change. */
export function useNoteBook(house: House): NoteBook {
  const [draft, setDraft] = useState({ home: house.id, notes: house.notes });
  const notes = draft.home === house.id ? draft.notes : house.notes;
  const { keep, store, error } = useNotes(house.id);
  const { later } = useDelayed();
  const change = (changed: Partial<Notes>) => {
    const all = { ...notes, ...changed };
    setDraft({ home: house.id, notes: all });
    keep(all);
    later(house.id, () => {
      store(all);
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
