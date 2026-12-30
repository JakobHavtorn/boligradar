import { useEffect, useRef, type ReactNode } from "react";

import { doubtsOf } from "./answerCopy";
import type { Field } from "./api";
import { useConversation, usePrivacy, type AnswerPart, type Exchange } from "./ask";
import { keyOf, useChats, writeDraft, type Subject } from "./chats";
import { CopyAnswer } from "./CopyAnswer";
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
  fields: Map<string, Field>;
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
  /** What stands in the row of buttons of a finished answer, before the one to copy it. */
  showActions?: (exchange: Exchange) => ReactNode;
  /** Opens the window that switches the model on. */
  onModel: () => void;
}

/** The questions and answers of one conversation, with the box for the next question. */
export function Conversation(props: ConversationProps) {
  const {
    subject,
    name,
    fields,
    isReady = true,
    example,
    nameOf,
    sourceOf,
    showPart,
    showMore,
    showActions,
    onModel,
  } = props;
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
  const canAsk = !isWaiting && !isOff;
  const send = () => {
    if (!text.trim() || !canAsk) return;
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
      fields={fields}
      nameOf={nameOf}
      sourceOf={sourceOf}
      showPart={showPart}
      showMore={showMore}
      showActions={showActions}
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
            {last.state === "done" && last.follow_ups.length > 0 && (
              <div className="follow-ups" role="group" aria-label="Ask next">
                {last.follow_ups.map((question) => (
                  <button
                    key={question}
                    disabled={!canAsk}
                    onClick={() => {
                      ask.mutate({ text: question, is_private_open: isPrivateOpen });
                    }}
                  >
                    {question}
                  </button>
                ))}
              </div>
            )}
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
          <button className="primary" disabled={!canAsk}>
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
              {subject.search === null && " in all searches"}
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

type AnswerProps = Pick<
  ConversationProps,
  "fields" | "nameOf" | "sourceOf" | "showPart" | "showMore" | "showActions"
> & {
  exchange: Exchange;
  onStop: () => void;
};

function Answer({
  exchange,
  fields,
  nameOf,
  sourceOf,
  showPart,
  showMore,
  showActions,
  onStop,
}: AnswerProps) {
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
      {state === "done" && (
        <div className="row answer-actions">
          {showActions?.(exchange)}
          <CopyAnswer exchange={exchange} fields={fields} />
        </div>
      )}
    </div>
  );
}

/** What is wrong with a part of an answer. */
const Doubts = ({ part }: { part: AnswerPart }) =>
  doubtsOf(part).map((doubt) => (
    <small className="doubt" key={doubt}>
      {doubt}
    </small>
  ));
