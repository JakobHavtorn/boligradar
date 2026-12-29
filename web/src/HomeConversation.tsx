import { useCorrection, useHouse, type Field, type House, type Value } from "./api";
import { LOOKED_UP, type AnswerPart } from "./ask";
import { Conversation, Doubts, type ConversationProps } from "./Conversation";
import { formatValue, sourceName } from "./format";
import { HomeLink, type OpenHome } from "./HomeLink";
import { useNoteBook } from "./noteBook";

type Props = Pick<ConversationProps, "name" | "onModel"> & {
  search: number;
  home: number;
  fields: Map<string, Field>;
  onOpen: OpenHome;
};

/** The questions about one home. Each part of an answer shows what it rests on. */
export function HomeConversation({ search, home, name, fields, onModel, onOpen }: Props) {
  const { data: house, error } = useHouse(search, home);
  return (
    <>
      {error && <p role="alert">Cannot open this home. {error.message}</p>}
      <Conversation
        subject={{ search, home }}
        name={name}
        isReady={house !== undefined}
        example="What if we put in 200,000 kr. more?"
        nameOf={(tool) => LOOKED_UP[tool]?.name ?? tool}
        showPart={(part) =>
          house && <PartOfAnswer part={part} search={search} house={house} fields={fields} onOpen={onOpen} />
        }
        showMore={({ question_for_agent: question }) =>
          question && house && <ForAgent question={question} house={house} />
        }
        onModel={onModel}
      />
    </>
  );
}

/** What nobody states, so that the household can ask the agent. */
function ForAgent({ question, house }: { question: string; house: House }) {
  const { notes, addQuestions, error } = useNoteBook(house);
  return (
    <div className="row">
      <span>
        Ask the agent: <span lang="da">{question}</span>
      </span>
      {notes.questions.some((one) => one.text === question) ? (
        <small>It is on your list.</small>
      ) : (
        <button
          onClick={() => {
            addQuestions([question]);
          }}
        >
          Add to your questions
        </button>
      )}
      {error && <small role="alert">Cannot store your notes. {error.message}</small>}
    </div>
  );
}

type PartProps = Pick<Props, "search" | "fields" | "onOpen"> & { part: AnswerPart; house: House };

/** The text stays plain text. Only this code makes links, and only to parts of the page of this home. */
function PartOfAnswer({ part, search, house, fields, onOpen }: PartProps) {
  const { text, quote, source, tool, fact, photo } = part;
  const field = fact ? fields.get(fact.key) : undefined;
  const link = (section: string, text: string) => (
    <HomeLink search={search} home={house.id} part={section} onOpen={onOpen}>
      {text}
    </HomeLink>
  );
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
          {source
            ? link("proof", `the text of ${sourceName(source)}`)
            : basis && link(basis.section, basis.name.toLowerCase())}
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
