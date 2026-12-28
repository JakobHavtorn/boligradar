import { useState } from "react";

import { useCorrection, type Field, type House, type Value } from "./api";
import { LOOKED_UP, useConversation, type AnswerPart, type Exchange } from "./ask";
import { formatDate, formatValue, sourceName } from "./format";
import { useModel } from "./model";
import type { NoteBook } from "./noteBook";

const PRIVACY = "boligradar:ask-without-private";

interface Props {
  search: number;
  house: House;
  fields: Map<string, Field>;
  notes: NoteBook;
}

/** Asks the model about this home. Each part of the answer shows what it rests on. */
export function AskSection({ search, house, fields, notes }: Props) {
  const { data: model } = useModel();
  const { exchanges, ask, stop, forget } = useConversation(search, house.id);
  const [text, setText] = useState("");
  const [isPrivateOpen, setIsPrivateOpen] = useState(() => localStorage.getItem(PRIVACY) === null);
  if (!model) return null;
  const last = exchanges.at(-1);
  const earlier = exchanges.slice(0, -1);
  const isAnswering = last?.state === "answering";
  const answer = (exchange: Exchange) => (
    <Answer
      key={exchange.at}
      exchange={exchange}
      house={house}
      fields={fields}
      notes={notes}
      onStop={() => {
        stop.mutate();
      }}
    />
  );
  return (
    <section aria-labelledby="ask">
      <h2 id="ask">Ask about this home</h2>
      {earlier.length > 0 && (
        <details>
          <summary>Earlier questions ({earlier.length})</summary>
          {earlier.map(answer)}
        </details>
      )}
      {last && answer(last)}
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
      {model.is_on && model.account && (
        <small>
          Your question and the data that it needs go to {model.account.provider}. The model can be wrong.
          Boligradar checks each quote and each number.
        </small>
      )}
      {last && (
        <button
          className="link"
          onClick={() => {
            forget.mutate();
          }}
        >
          Delete this conversation
        </button>
      )}
    </section>
  );
}

interface AnswerProps {
  exchange: Exchange;
  house: House;
  fields: Map<string, Field>;
  notes: NoteBook;
  onStop: () => void;
}

function Answer({ exchange, house, fields, notes, onStop }: AnswerProps) {
  const { question, state, parts, looked_up: lookedUp, problem, question_for_agent: forAgent } = exchange;
  const names = lookedUp.map((tool) => LOOKED_UP[tool]?.name ?? tool);
  const isListed = notes.notes.questions.some((one) => one.text === forAgent);
  return (
    <div className="answer">
      <h3>{question}</h3>
      <div aria-live="polite">
        {parts.map((part, index) => (
          <PartOfAnswer key={index} part={part} house={house} fields={fields} />
        ))}
      </div>
      {exchange.is_old && (
        <small className="doubt">
          Answered on {formatDate(exchange.at)}. The data has changed since, so ask again.
        </small>
      )}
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

interface PartProps {
  part: AnswerPart;
  house: House;
  fields: Map<string, Field>;
}

/** The text stays plain text. Only this code makes links, and only to parts of this page. */
function PartOfAnswer({ part, house, fields }: PartProps) {
  const { text, quote, source, tool, doubts, numbers, fact } = part;
  const field = fact ? fields.get(fact.key) : undefined;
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
      {fact && field && <SaveFact house={house} field={field} value={fact.value} />}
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

/** Saves what the quote proves as the user's own word about the home, if that is new. */
function SaveFact({ house, field, value }: { house: House; field: Field; value: Value }) {
  const { mutate, error } = useCorrection(house.id);
  const shown = `${field.label}: ${formatValue(field, value)}`;
  if (house.values[field.key] === value) return <small>{shown} is in the values of this home.</small>;
  return (
    <p>
      <button
        onClick={() => {
          mutate({ fact: field.key, value });
        }}
      >
        Save as {shown}
      </button>
      {error && <small role="alert">{error.message}</small>}
    </p>
  );
}
