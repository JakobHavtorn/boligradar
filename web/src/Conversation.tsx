import { Fragment, useState, type ReactNode } from "react";

import { useConversation, usePrivacy, type AnswerPart, type Exchange } from "./ask";
import { formatDate } from "./format";
import { useModel } from "./model";

interface Props {
  search: number;
  /** `null` for all homes of the search. */
  home: number | null;
  title: string;
  /** The level of the title, for where it stands on the page. */
  heading?: "h2" | "h3";
  /** A question to show in the empty box. */
  example: string;
  /** Says what a tool looks at. */
  nameOf: (tool: string) => string;
  showPart: (part: AnswerPart) => ReactNode;
  /** What stands below an answer. */
  showMore: (exchange: Exchange) => ReactNode;
}

/** The questions about one home or about all homes of a search, with the box for the next one. */
export function Conversation(props: Props) {
  const { search, home, title, heading: Heading = "h2", example, nameOf, showPart, showMore } = props;
  const { data: model } = useModel();
  const { exchanges, ask, stop, forget } = useConversation(search, home);
  const [text, setText] = useState("");
  const [isPrivateOpen, setIsPrivateOpen] = usePrivacy();
  if (!model) return null;
  const last = exchanges.at(-1);
  const earlier = exchanges.slice(0, -1);
  const isAnswering = last?.state === "answering";
  const answer = (exchange: Exchange) => (
    <Answer
      key={exchange.at}
      exchange={exchange}
      nameOf={nameOf}
      showPart={showPart}
      showMore={showMore}
      onStop={() => {
        stop.mutate();
      }}
    />
  );
  return (
    <section aria-labelledby="ask">
      <Heading id="ask">{title}</Heading>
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
          placeholder={example}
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
              setIsPrivateOpen(!isPrivateOpen);
            }}
          />{" "}
          The model may see your budget, places, wishes, notes and assessments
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

type AnswerProps = Pick<Props, "nameOf" | "showPart" | "showMore"> & {
  exchange: Exchange;
  onStop: () => void;
};

function Answer({ exchange, nameOf, showPart, showMore, onStop }: AnswerProps) {
  const { question, state, parts, remarks, problem } = exchange;
  const names = exchange.looked_up.map((tool) => nameOf(tool).toLowerCase());
  return (
    <div className="answer">
      <h3>{question}</h3>
      <div aria-live="polite">
        {parts.map((part, index) => (
          <Fragment key={index}>{showPart(part)}</Fragment>
        ))}
      </div>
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
export function Doubts({ part: { doubts, numbers } }: { part: AnswerPart }) {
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
