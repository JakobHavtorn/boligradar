import { useEffect, useRef, type ReactNode } from "react";

import { useConversation, usePrivacy, type AnswerPart, type Exchange } from "./ask";
import { keyOf, useChats, writeDraft, type Subject } from "./chats";
import { formatDate } from "./format";
import { Help } from "./Help";
import { useModel } from "./model";
import { useSources, type SourceOf } from "./Sources";

/** A part of an answer, with the number of its source for the end of its text. */
export interface ShownPart {
  part: AnswerPart;
  exchange: Exchange;
  mark: ReactNode;
}

export interface ConversationProps {
  subject: Subject;
  /** The address of the home, or the name of the search. */
  name: string;
  /** Whether `showPart` can show the parts already. */
  isReady?: boolean;
  /** A question to show before the first one. */
  example: string;
  /** Says what a tool looks at. */
  nameOf: (tool: string) => string;
  sourceOf: SourceOf;
  showPart: (shown: ShownPart) => ReactNode;
  /** What stands below an answer. */
  showMore: (exchange: Exchange) => ReactNode;
  /** Opens the window that switches the model on. */
  onModel: () => void;
}

/** The questions and answers of one conversation, with the box for the next question. */
export function Conversation(props: ConversationProps) {
  const { subject, name, isReady = true, example, nameOf, sourceOf, showPart, showMore, onModel } = props;
  const { data: model } = useModel();
  const { exchanges: stored, error, ask, stop, forget } = useConversation(subject);
  const exchanges = isReady ? stored : [];
  const text = useChats().all.find((one) => keyOf(one) === keyOf(subject))?.draft ?? "";
  const [isPrivateOpen, setIsPrivateOpen] = usePrivacy();
  const isOff = model?.is_on === false;
  const last = exchanges.at(-1);
  const isWaiting = stored.at(-1)?.state === "answering" || ask.isPending;
  const newest = useRef<HTMLDivElement>(null);
  // The newest question goes to the top. The user then reads the answer from its start while it grows.
  useEffect(() => {
    const thread = newest.current?.parentElement;
    if (newest.current && thread) thread.scrollTop = newest.current.offsetTop;
  }, [last?.at]);
  const send = () => {
    if (!text.trim() || isWaiting || isOff) return;
    const asked = { text, is_private_open: isPrivateOpen };
    ask.mutate(asked, {
      onSuccess: () => {
        writeDraft(subject, "");
      },
    });
  };
  const answer = (exchange: Exchange) => (
    <Answer
      key={exchange.at}
      exchange={exchange}
      nameOf={nameOf}
      sourceOf={sourceOf}
      showPart={showPart}
      showMore={showMore}
      onStop={() => {
        stop.mutate();
      }}
    />
  );
  return (
    <>
      <div className="thread">
        {error && <p role="alert">{error.message}</p>}
        {exchanges.slice(0, -1).map(answer)}
        {last ? (
          <div ref={newest}>
            {answer(last)}
            <button
              className="link"
              onClick={() => {
                forget.mutate();
              }}
            >
              Delete this conversation
            </button>
          </div>
        ) : (
          isReady && !error && <small>Such as: {example}</small>
        )}
      </div>
      <form
        className="chat-form"
        onSubmit={(event) => {
          event.preventDefault();
          send();
        }}
      >
        {[ask, stop, forget].map(
          (action, at) =>
            action.error && (
              <p role="alert" key={at}>
                {action.error.message}
              </p>
            ),
        )}
        <div className="chat-question">
          <textarea
            aria-label="Your question"
            placeholder={`Ask about ${name}`}
            rows={1}
            value={text}
            disabled={isOff}
            onChange={(event) => {
              writeDraft(subject, event.target.value);
            }}
            onKeyDown={(event) => {
              if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) return;
              event.preventDefault();
              send();
            }}
          />
          <button className="primary" disabled={isOff || isWaiting}>
            Ask
          </button>
        </div>
        {isOff && (
          <p className="row model-off">
            The model is off.
            <button type="button" onClick={onModel}>
              Open Model
            </button>
          </p>
        )}
        {model?.is_on && (
          <small>
            <label>
              <input
                type="checkbox"
                checked={isPrivateOpen}
                onChange={() => {
                  setIsPrivateOpen(!isPrivateOpen);
                }}
              />{" "}
              The model may see what you entered
            </label>
          </small>
        )}
        {model?.is_on && model.account && (
          <small>
            Questions go to {model.account.provider}. The model can be wrong.
            <Help of="what goes to the model">
              Your question and the data that it needs go there. With the tick above, that can also be your
              budget, places, wishes, notes and assessments. Boligradar checks each quote and each number of
              the answer.
            </Help>
          </small>
        )}
      </form>
    </>
  );
}

type AnswerProps = Pick<ConversationProps, "nameOf" | "sourceOf" | "showPart" | "showMore"> & {
  exchange: Exchange;
  onStop: () => void;
};

function Answer({ exchange, nameOf, sourceOf, showPart, showMore, onStop }: AnswerProps) {
  const { question, state, parts, remarks, problem } = exchange;
  const sources = useSources(parts, sourceOf);
  const names = exchange.looked_up.map((tool) => nameOf(tool).toLowerCase());
  return (
    <div className="answer">
      <h3>{question}</h3>
      {parts.map((part, index) => (
        <div key={index} className="part">
          {showPart({ part, exchange, mark: sources.markOf(index) })}
          <Doubts part={part} />
        </div>
      ))}
      {sources.list}
      {remarks.map((remark) => (
        <small key={remark}>{remark}</small>
      ))}
      {exchange.is_old && (
        <small className="doubt">
          Answered on {formatDate(exchange.at)}. The data has changed since, so ask again.
        </small>
      )}
      {state === "answering" && (
        <p className="row" role="status">
          {names.length > 0 ? `The model looks at: ${names.join(", ")}.` : "The model thinks."}
          <button onClick={onStop}>Stop</button>
        </p>
      )}
      {state === "stopped" && <p>You stopped the answer.</p>}
      {problem && <p role="alert">{problem}</p>}
      {showMore(exchange)}
    </div>
  );
}

/** What is wrong with a part of an answer. */
function Doubts({ part: { doubts, numbers } }: { part: AnswerPart }) {
  return (
    <>
      {doubts.includes("unknown_number") && (
        <small className="doubt">Boligradar does not know this number: {numbers.join(", ")}</small>
      )}
      {doubts.includes("no_such_quote") && (
        <small className="doubt">The model gave a quote that is in no text of the home</small>
      )}
      {doubts.includes("no_such_photo") && (
        <small className="doubt">The model named a photo that it did not look at</small>
      )}
      {doubts.includes("no_such_home") && (
        <small className="doubt">The model named a home that it did not find in this search</small>
      )}
      {doubts.includes("no_basis") && (
        <small className="doubt">The model does not say where this is from</small>
      )}
    </>
  );
}
