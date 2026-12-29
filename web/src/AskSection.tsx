import { useCorrection, type Field, type House, type Value } from "./api";
import { LOOKED_UP, type AnswerPart } from "./ask";
import { Conversation, Doubts } from "./Conversation";
import { formatValue, sourceName } from "./format";
import type { NoteBook } from "./noteBook";

interface Props {
  search: number;
  house: House;
  fields: Map<string, Field>;
  notes: NoteBook;
}

/** Asks the model about this home. Each part of the answer shows what it rests on. */
export function AskSection({ search, house, fields, notes }: Props) {
  return (
    <Conversation
      search={search}
      home={house.id}
      title="Ask about this home"
      heading="h3"
      example="What if we put in 200,000 kr. more?"
      nameOf={(tool) => LOOKED_UP[tool]?.name ?? tool}
      showPart={(part) => <PartOfAnswer part={part} house={house} fields={fields} />}
      showMore={({ question_for_agent: question }) =>
        question && <ForAgent question={question} notes={notes} />
      }
    />
  );
}

/** What nobody states, so that the household can ask the agent. */
function ForAgent({ question, notes }: { question: string; notes: NoteBook }) {
  return (
    <p className="row">
      <span>
        Ask the agent: <span lang="da">{question}</span>
      </span>
      {notes.notes.questions.some((one) => one.text === question) ? (
        <small>It is on your list.</small>
      ) : (
        <button
          onClick={() => {
            notes.addQuestions([question]);
          }}
        >
          Add to your questions
        </button>
      )}
    </p>
  );
}

interface PartProps {
  part: AnswerPart;
  house: House;
  fields: Map<string, Field>;
}

/** The text stays plain text. Only this code makes links, and only to parts of this page. */
function PartOfAnswer({ part, house, fields }: PartProps) {
  const { text, quote, source, tool, fact, photo } = part;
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
      {photo && (
        <figure className="seen-photo">
          <a href={photo.url} target="_blank" rel="noreferrer">
            <img
              src={photo.url}
              alt={photo.caption ?? "The photo that the model looked at"}
              loading="lazy"
              referrerPolicy="no-referrer"
            />
          </a>
          <figcaption>
            <small>Seen in a photo, so less certain than a text. Look at it too.</small>
          </figcaption>
        </figure>
      )}
      {(source ?? basis) && (
        <small>
          From{" "}
          {source ? (
            <a href="#proof">the text of {sourceName(source)}</a>
          ) : (
            basis && <a href={`#${basis.section}`}>{basis.name.toLowerCase()}</a>
          )}
        </small>
      )}
      {fact && field && <SaveFact house={house} field={field} value={fact.value} />}
      <Doubts part={part} />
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
