import { useState } from "react";
import { Check, Copy } from "lucide-react";
import { useMutation } from "@tanstack/react-query";

import type { House } from "./api";
import { RemoveButton } from "./editor/RemoveButton";
import { mailto } from "./mail";
import type { NoteBook } from "./noteBook";

/** What the user writes about a home. */
export function NoteSection({ house, book }: { house: House; book: NoteBook }) {
  const { notes, change, addQuestions, error } = book;
  const [question, setQuestion] = useState("");
  const { questions } = notes;
  const open = questions.filter((one) => !one.is_answered).map((one) => one.text);
  const suggested = house.reading.questions.filter((text) => !questions.some((one) => one.text === text));
  return (
    <section aria-labelledby="notes">
      <h3 id="notes">Your notes</h3>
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
                  addQuestions([text]);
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
          addQuestions([question.trim()]);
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
      {open.length > 0 && <WriteToAgent house={house} open={open} />}
      {error && <p role="alert">Cannot store your notes. {error.message}</p>}
      <small>Only on this computer.</small>
    </section>
  );
}

/** The draft email to the agent with the open questions. The user sends it from their own mail program. */
function WriteToAgent({ house, open }: { house: House; open: string[] }) {
  const { listing, street, postcode, city } = house;
  const address = `${street}, ${postcode} ${city}`;
  const named = `${address}${listing.case_number ? ` (sag ${listing.case_number})` : ""}`;
  const subject = `Spørgsmål til ${named}`;
  const body = [
    "Hej",
    "",
    `Jeg er interesseret i boligen ${named}, og har nogle spørgsmål:`,
    "",
    ...open.map((text, index) => `${index + 1}. ${text}`),
    "",
    "Venlig hilsen",
  ].join("\n");
  return (
    <p className="row">
      <a href={mailto(listing.email, subject, body)}>Write to the agent</a>
      <CopyMail subject={subject} body={body} />
      <small>
        {listing.email ? (
          "Opens an email in Danish in your own mail program. Boligradar sends nothing."
        ) : (
          <>
            Opens an email in Danish with no recipient, because we know no address of the agent.{" "}
            <a href={listing.url} target="_blank" rel="noreferrer">
              Open the listing
            </a>{" "}
            and write the address in your mail program. Boligradar sends nothing.
          </>
        )}
      </small>
    </p>
  );
}

/** Copies the subject and the body, for a mail program that takes no long mailto link. */
function CopyMail({ subject, body }: { subject: string; body: string }) {
  const { mutate, isSuccess, error } = useMutation({
    mutationFn: () => navigator.clipboard.writeText([subject, "", body].join("\n")),
  });
  return (
    <>
      <button
        aria-label="Copy the email"
        title={isSuccess ? "Copied" : "Copy the email"}
        onClick={() => {
          mutate();
        }}
      >
        {isSuccess ? <Check /> : <Copy />}
      </button>
      {isSuccess && <span role="status">Copied.</span>}
      {error && <small role="alert">The browser did not allow it. {error.message}</small>}
    </>
  );
}
