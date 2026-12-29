import { useState } from "react";

import { useNotes, type House, type Notes } from "./api";
import { RemoveButton } from "./editor/RemoveButton";
import { useDelayed } from "./useDelayed";

/** What the user writes about a home. It is stored a moment after each change. */
export function NoteSection({ house }: { house: House }) {
  const [notes, setNotes] = useState(house.notes);
  const [question, setQuestion] = useState("");
  const { keep, store, error } = useNotes(house.id);
  const { later } = useDelayed();

  const change = (changed: Partial<Notes>) => {
    const all = { ...notes, ...changed };
    setNotes(all);
    keep(all);
    later(house.id, () => {
      store(all);
    });
  };
  const { questions } = notes;
  const suggested = house.reading.questions.filter((text) => !questions.some((one) => one.text === text));
  return (
    <section>
      <h2>Your notes</h2>
      <textarea
        aria-label="Notes"
        placeholder="What did you notice at the viewing?"
        rows={3}
        value={notes.text}
        onChange={(event) => {
          change({ text: event.target.value });
        }}
      />
      <h3>Questions for the agent</h3>
      {questions.length > 0 && (
        <ul className="questions">
          {questions.map((one, index) => (
            <li key={index}>
              <label>
                <input
                  type="checkbox"
                  checked={one.is_answered}
                  onChange={(event) => {
                    change({
                      questions: questions.with(index, { ...one, is_answered: event.target.checked }),
                    });
                  }}
                />
                {one.text}
              </label>
              <RemoveButton
                label={`Remove the question: ${one.text}`}
                onRemove={() => {
                  change({ questions: questions.toSpliced(index, 1) });
                }}
              />
            </li>
          ))}
        </ul>
      )}
      {suggested.length > 0 && (
        <ul className="questions" aria-label="Questions that the model suggests">
          {suggested.map((text) => (
            <li key={text}>
              <span lang="da">{text}</span>
              <button
                aria-label={`Add the question: ${text}`}
                onClick={() => {
                  change({ questions: [...questions, { text, is_answered: false }] });
                }}
              >
                Add
              </button>
            </li>
          ))}
        </ul>
      )}
      <form
        className="new-question"
        onSubmit={(event) => {
          event.preventDefault();
          if (!question.trim()) return;
          change({ questions: [...questions, { text: question.trim(), is_answered: false }] });
          setQuestion("");
        }}
      >
        <input
          type="text"
          aria-label="New question"
          placeholder="How old is the roof?"
          value={question}
          onChange={(event) => {
            setQuestion(event.target.value);
          }}
        />
        <button>Add</button>
      </form>
      {error && <p role="alert">Cannot store your notes. {error.message}</p>}
      <small>Only on this computer.</small>
    </section>
  );
}
