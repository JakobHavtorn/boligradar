import { ArrowUp, CornerDownRight, Lock, LockOpen, Square } from "lucide-react";
import { useEffect, useRef, type ReactNode } from "react";

import { AnswerText, type AnswerTextProps } from "./AnswerText";
import type { Field } from "./api";
import { useConversation, usePrivacy, type Exchange } from "./ask";
import { keyOf, useChats, writeDraft, type Subject } from "./chats";
import { CopyAnswer } from "./CopyAnswer";
import { formatDate, formatMoment } from "./format";
import { Help } from "./Help";
import { useModel } from "./model";
import { ReadAloud, SpeechHelp } from "./ReadAloud";

export interface ConversationProps extends Omit<AnswerTextProps, "exchange"> {
  subject: Subject;
  /** The address of the home, or the name of the search. */
  name: string;
  fields: Map<string, Field>;
  /** Whether the parts can be shown already. */
  isReady?: boolean;
  /** A question to show before the first one. */
  example: string;
  /** Says what a tool looks at. */
  nameOf: (tool: string) => string;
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
    showWords,
    showBelow,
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
      showWords={showWords}
      showBelow={showBelow}
      showMore={showMore}
      showActions={showActions}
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
                    <CornerDownRight /> {question}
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
        <div className="chat-field">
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
          <div className="row spread">
            {model?.is_on ? (
              <button
                type="button"
                className="chat-lock"
                title={`${isPrivateOpen ? "The model may see" : "The model does not see"} what you entered${subject.search === null ? " in all searches" : ""}: your budget, places, wishes, notes and assessments. Press to change it`}
                onClick={() => {
                  setIsPrivateOpen(!isPrivateOpen);
                }}
              >
                {isPrivateOpen ? <LockOpen /> : <Lock />} {isPrivateOpen ? "Sees your entries" : "Private"}
              </button>
            ) : (
              <span />
            )}
            {isWaiting ? (
              <button
                type="button"
                className="chat-send"
                aria-label="Stop"
                title="Stop"
                onClick={() => {
                  stop.mutate();
                }}
              >
                <Square />
              </button>
            ) : (
              <button className="chat-send" aria-label="Ask" title="Ask (Enter)" disabled={!canAsk}>
                <ArrowUp />
              </button>
            )}
          </div>
        </div>
        {isOff && (
          <p className="row model-off">
            The model is off.
            <button type="button" onClick={onModel}>
              Open Model
            </button>
          </p>
        )}
        {model?.is_on && model.account && (
          <small>
            Questions go to {model.account.provider}. The model can be wrong.
            <Help of="what goes to the model">
              Your question and the data that it needs go there. With the open lock, that can also be your
              budget, places, wishes, notes and assessments. Boligradar checks each quote and each number of
              the answer.
              <SpeechHelp />
            </Help>
          </small>
        )}
      </form>
    </>
  );
}

type AnswerProps = Omit<AnswerTextProps, "exchange"> &
  Pick<ConversationProps, "fields" | "nameOf" | "showMore" | "showActions"> & {
    exchange: Exchange;
  };

function Answer({ exchange, fields, nameOf, showMore, showActions, ...text }: AnswerProps) {
  const { question, state, remarks, problem } = exchange;
  const names = exchange.looked_up.map((tool) => nameOf(tool).toLowerCase());
  return (
    <div className="answer">
      <h3>{question}</h3>
      <AnswerText exchange={exchange} {...text} />
      {remarks.map((remark) => (
        <small key={remark}>{remark}</small>
      ))}
      {exchange.is_old && (
        <small className="doubt">
          Answered on {formatDate(exchange.at)}. The data has changed since, so ask again.
        </small>
      )}
      {state === "answering" && (
        <p className="chat-waits" role="status">
          <i className="talk-sign answering" />{" "}
          {names.length > 0 ? `The model looks at: ${names.join(", ")}.` : "The model thinks."}
        </p>
      )}
      {state === "stopped" && <p>You stopped the answer.</p>}
      {problem && <p role="alert">{problem}</p>}
      {showMore(exchange)}
      {state === "done" && (
        <div className="row answer-actions">
          <CopyAnswer exchange={exchange} fields={fields} />
          <ReadAloud exchange={exchange} fields={fields} />
          {showActions?.(exchange)}
          <small>{formatMoment(exchange.at)}</small>
        </div>
      )}
    </div>
  );
}
