import { useState } from "react";

import { useNotes, type House, type Notes } from "./api";
import { useDelayed } from "./useDelayed";

export interface NoteBook {
  notes: Notes;
  change: (changed: Partial<Notes>) => void;
  /** Puts a question on the list for the agent. */
  addQuestion: (text: string) => void;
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
  const addQuestion = (text: string) => {
    change({ questions: [...notes.questions, { text, is_answered: false }] });
  };
  return { notes, change, addQuestion, error };
}
