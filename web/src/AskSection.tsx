import { useState } from "react";

import type { House } from "./api";
import { LOOKED_UP, useQuestion, type AnswerPart, type Exchange } from "./ask";
import { sourceName } from "./format";
import { useModel } from "./model";
import type { NoteBook } from "./noteBook";

const PRIVACY = "boligradar:ask-without-private";

interface Props {
  search: number;
  house: House;
  notes: NoteBook;
}

/** Asks the model about this home. Each part of the answer shows what it rests on. */
export function AskSection({ search, house, notes }: Props) {
  const { data: model } = useModel();
  const { exchange, ask, stop } = useQuestion(search, house.id);
  const [text, setText] = useState("");
  const [isPrivateOpen, setIsPrivateOpen] = useState(() => localStorage.getItem(PRIVACY) === null);
  if (!model) return null;
  const isAnswering = exchange?.state === "answering";
  return (
    <section aria-labelledby="ask">
      <h2 id="ask">Ask about this home</h2>
      <form
        className="new-question"
        onSubmit={(event) => {
          event.preventDefault();
          if (!text.trim() || isAnswering) return;
          ask.mutate(
            { text, is_private_open: isPrivateOpen },
            {
              onSuccess: () => {
                setText("");
              },
            },
          );
        }}
      >
        <input
          type="text"
          aria-label="Your question"
          placeholder="What if we put in 200,000 kr. more?"
          value={text}
          disabled={!model.is_on}
          onChange={(event) => {
            setText(event.target.value);
          }}
        />
        <button disabled={!model.is_on || isAnswering || ask.isPending}>Ask</button>
      </form>
      {model.is_on ? (
        <label>
          <input
            type="checkbox"
            checked={isPrivateOpen}
            onChange={() => {
              if (isPrivateOpen) localStorage.setItem(PRIVACY, "1");
              else localStorage.removeItem(PRIVACY);
              setIsPrivateOpen(!isPrivateOpen);
            }}
          />{" "}
          The model may see your budget, places, wishes, notes and ratings
        </label>
      ) : (
        <small>The model is off. Switch it on under Model, at the top.</small>
      )}
      {ask.error && <p role="alert">{ask.error.message}</p>}
      {exchange && (
        <Answer
          exchange={exchange}
          notes={notes}
          onStop={() => {
            stop.mutate();
          }}
        />
      )}
      {model.is_on && model.account && (
        <small>
          Your question and the data that it needs go to {model.account.provider}. The model can be wrong.
          Boligradar checks each quote and each number.
        </small>
      )}
    </section>
  );
}

interface AnswerProps {
  exchange: Exchange;
  notes: NoteBook;
  onStop: () => void;
}

function Answer({ exchange, notes, onStop }: AnswerProps) {
  const { question, state, parts, looked_up: lookedUp, problem, question_for_agent: forAgent } = exchange;
  const names = lookedUp.map((tool) => LOOKED_UP[tool]?.name ?? tool);
  const isListed = notes.notes.questions.some((one) => one.text === forAgent);
  return (
    <div className="answer">
      <h3>{question}</h3>
      <div aria-live="polite">
        {parts.map((part, index) => (
          <PartOfAnswer key={index} part={part} />
        ))}
      </div>
      {state === "answering" && (
        <p className="row" role="status">
          {names.length > 0 ? `The model looks at: ${names.join(", ").toLowerCase()}.` : "The model thinks."}
          <button onClick={onStop}>Stop</button>
        </p>
      )}
      {state === "stopped" && <p>You stopped the answer.</p>}
      {problem && <p role="alert">{problem}</p>}
      {forAgent && (
        <p className="row">
          <span>
            Ask the agent: <span lang="da">{forAgent}</span>
          </span>
          {isListed ? (
            <small>It is on your list.</small>
          ) : (
            <button
              onClick={() => {
                notes.addQuestion(forAgent);
              }}
            >
              Add to your questions
            </button>
          )}
        </p>
      )}
    </div>
  );
}

/** The text stays plain text. Only this code makes links, and only to parts of this page. */
function PartOfAnswer({ part }: { part: AnswerPart }) {
  const { text, quote, source, tool, doubts, numbers } = part;
  const basis = tool ? LOOKED_UP[tool] : undefined;
  return (
    <div className="part">
      <p>{text}</p>
      {quote && (
        <q lang="da" className="evidence">
          {quote}
        </q>
      )}
      {(source ?? basis) && (
        <small>
          From{" "}
          {source ? (
            <a href="#reading">the text of {sourceName(source)}</a>
          ) : (
            basis && <a href={`#${basis.section}`}>{basis.name.toLowerCase()}</a>
          )}
        </small>
      )}
      {doubts.includes("unknown_number") && (
        <small className="doubt">Boligradar does not know this number: {numbers.join(", ")}</small>
      )}
      {doubts.includes("no_such_quote") && (
        <small className="doubt">The model gave a quote that is in no text of this home</small>
      )}
      {doubts.includes("no_basis") && (
        <small className="doubt">The model does not say where this is from</small>
      )}
    </div>
  );
}
