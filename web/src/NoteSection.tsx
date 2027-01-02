import { useState } from "react";
import { Check, Copy } from "lucide-react";
import { useMutation } from "@tanstack/react-query";

import type { House } from "./api";
import { RemoveButton } from "./editor/RemoveButton";
import { mailto } from "./mail";
import type { NoteBook } from "./noteBook";
import { texts } from "./texts";

/** What the user writes about a home. */
export function NoteSection({ house, book }: { house: House; book: NoteBook }) {
  const { notes, change, addQuestions, error } = book;
  const [question, setQuestion] = useState("");
  const words = texts().home.notes;
  const { questions } = notes;
  const open = questions.filter((one) => !one.is_answered).map((one) => one.text);
  const suggested = house.reading.questions.filter((text) => !questions.some((one) => one.text === text));
  return (
    <section aria-labelledby="notes">
      <h3 id="notes">{words.yourNotes}</h3>
      <textarea
        aria-label={words.notes}
        placeholder={words.placeholder}
        rows={3}
        value={notes.text}
        onChange={(event) => {
          change({ text: event.target.value });
        }}
      />
      <h3>{words.questions}</h3>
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
                label={words.removeQuestion(one.text)}
                onRemove={() => {
                  change({ questions: questions.toSpliced(index, 1) });
                }}
              />
            </li>
          ))}
        </ul>
      )}
      {suggested.length > 0 && (
        <ul className="questions" aria-label={words.suggested}>
          {suggested.map((text) => (
            <li key={text}>
              <span lang="da">{text}</span>
              <button
                aria-label={words.addQuestion(text)}
                onClick={() => {
                  addQuestions([text]);
                }}
              >
                {words.add}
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
          aria-label={words.newQuestion}
          placeholder={words.newPlaceholder}
          value={question}
          onChange={(event) => {
            setQuestion(event.target.value);
          }}
        />
        <button>{words.add}</button>
      </form>
      {open.length > 0 && <WriteToAgent house={house} open={open} />}
      {error && <p role="alert">{words.cannotStore(error.message)}</p>}
      <small>{words.onlyHere}</small>
    </section>
  );
}

/** The draft email to the agent with the open questions. The user sends it from their own mail program. */
function WriteToAgent({ house, open }: { house: House; open: string[] }) {
  const { listing, street, postcode, city } = house;
  const words = texts().home.agentMail;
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
      <a href={mailto(listing.email, subject, body)}>{words.write}</a>
      <CopyMail subject={subject} body={body} />
      <small>
        {listing.email ? (
          <>
            {words.questionsWithRecipient(listing.shop ?? listing.agent)} {words.sendsNothing}
          </>
        ) : (
          <>
            {words.questionsWithoutRecipient}{" "}
            <a href={listing.url} target="_blank" rel="noreferrer">
              {words.openListing}
            </a>{" "}
            {words.writeAddress} {words.sendsNothing}
          </>
        )}
      </small>
    </p>
  );
}

/** Copies the subject and the body, for a mail program that takes no long mailto link. */
function CopyMail({ subject, body }: { subject: string; body: string }) {
  const words = texts().home.agentMail;
  const { mutate, isSuccess, error } = useMutation({
    mutationFn: () => navigator.clipboard.writeText([subject, "", body].join("\n")),
  });
  return (
    <>
      <button
        aria-label={words.copy}
        title={isSuccess ? words.copied : words.copy}
        onClick={() => {
          mutate();
        }}
      >
        {isSuccess ? <Check /> : <Copy />}
      </button>
      {isSuccess && <span role="status">{words.copiedStatus}</span>}
      {error && <small role="alert">{words.refused(error.message)}</small>}
    </>
  );
}
