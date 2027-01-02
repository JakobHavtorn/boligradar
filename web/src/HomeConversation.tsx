import { ComparisonTable } from "./AnswerTable";
import { useCorrection, useHouse, type Field, type House, type Value } from "./api";
import { lookedUp, type AnswerPart } from "./ask";
import { Conversation, type ConversationProps } from "./Conversation";
import { formatValue, sourceName } from "./format";
import { HomeLink, type OpenHome } from "./HomeLink";
import { useLanguage } from "./language";
import { useNoteBook } from "./noteBook";
import type { QuestionForAgent } from "./server";
import type { Source } from "./Sources";
import { texts, write } from "./texts";

type Props = Pick<ConversationProps, "name" | "onModel"> & {
  search: number;
  home: number;
  fields: Map<string, Field>;
  onOpen: OpenHome;
};

/** The questions about one home. Each part of an answer shows what it rests on. */
export function HomeConversation({ search, home, name, fields, onModel, onOpen }: Props) {
  const { data: house, error } = useHouse(search, home);
  const words = texts().home.chat;
  /** Only this code makes links, and only to parts of the page of this home. */
  const sourceOf = ({ source, tool }: AnswerPart): Source | null => {
    const basis = tool ? lookedUp()[tool] : undefined;
    const [section, text] = source
      ? ["proof", words.textOf(sourceName(source))]
      : [basis?.section, basis?.name];
    if (!section) return null;
    const link = (
      <HomeLink search={search} home={home} part={section} onOpen={onOpen}>
        {text}
      </HomeLink>
    );
    // The name of a document says its kind. That of a listing says only who wrote it.
    const isListing = source && tool !== "documents";
    return {
      key: source ?? section,
      label: isListing ? words.listingLabel : (source ?? basis?.label ?? ""),
      name: link,
    };
  };
  return (
    <>
      {error && <p role="alert">{texts().home.cannotOpen(error.message)}</p>}
      <Conversation
        subject={{ search, home }}
        name={name}
        fields={fields}
        isReady={house !== undefined}
        example={words.example}
        nameOf={(tool) => lookedUp()[tool]?.name ?? tool}
        sourceOf={sourceOf}
        showWords={(words) => words}
        showBelow={({ part }) => house && <BelowPart part={part} house={house} fields={fields} />}
        showMore={({ question_for_agent: question }) =>
          question && house && <ForAgent question={question} house={house} />
        }
        onModel={onModel}
      />
    </>
  );
}

/** What nobody states, so that the household can ask the agent.
 *
 * The question stays in Danish, because the agent reads it. On an English page, the English stands beside
 * it, as in a viewing.
 */
function ForAgent({ question, house }: { question: QuestionForAgent; house: House }) {
  const { notes, addQuestions, error } = useNoteBook(house);
  const language = useLanguage();
  const words = texts().home.chat;
  return (
    <div className="row">
      <span>
        {words.askAgent}
        <span lang="da">{question.danish}</span>
        {question.english && language === "en" && <small>{question.english}</small>}
      </span>
      {notes.questions.some((one) => one.text === question.danish) ? (
        <small>{words.onYourList}</small>
      ) : (
        <button
          onClick={() => {
            addQuestions([question.danish]);
          }}
        >
          {words.addToQuestions}
        </button>
      )}
      {error && <small role="alert">{texts().home.notes.cannotStore(error.message)}</small>}
    </div>
  );
}

type BelowProps = Pick<Props, "fields"> & { part: AnswerPart; house: House };

function BelowPart({ part: { fact, photo, comparison }, house, fields }: BelowProps) {
  const field = fact ? fields.get(fact.key) : undefined;
  const words = texts().home.chat;
  return (
    <>
      {comparison && <ComparisonTable comparison={comparison} />}
      {photo && (
        <figure className="seen-photo">
          <a href={photo.url} target="_blank" rel="noreferrer">
            <img
              src={photo.url}
              alt={photo.caption ?? words.photoLookedAt}
              loading="lazy"
              referrerPolicy="no-referrer"
            />
          </a>
          <figcaption>
            <small>{words.seenInPhoto}</small>
          </figcaption>
        </figure>
      )}
      {fact && field && <SaveFact house={house} field={field} value={fact.value} />}
    </>
  );
}

/** Saves what the quote proves as the user's own word about the home, if that is new. */
function SaveFact({ house, field, value }: { house: House; field: Field; value: Value }) {
  const { mutate, error } = useCorrection(house.id);
  const words = texts().home.chat;
  const shown = `${write(field.label)}: ${formatValue(field, value)}`;
  if (house.values[field.key] === value) return <small>{words.inValues(shown)}</small>;
  return (
    <p>
      <button
        onClick={() => {
          mutate({ fact: field.key, value });
        }}
      >
        {words.saveAs(shown)}
      </button>
      {error && <small role="alert">{error.message}</small>}
    </p>
  );
}
