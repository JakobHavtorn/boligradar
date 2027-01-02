import { Fragment, type ReactNode } from "react";

import { blocksOf, doubtsOf, splitLead, type Statement } from "./answerForm";
import type { AnswerPart, Exchange } from "./ask";
import { Help } from "./Help";
import { SourceLabel, sourcesOf, type SourceOf } from "./Sources";
import { texts } from "./texts";

/** A part of an answer, in the answer that it belongs to. */
export interface ShownPart {
  part: AnswerPart;
  exchange: Exchange;
}

export interface AnswerTextProps {
  exchange: Exchange;
  sourceOf: SourceOf;
  /** Shows words of a part, such as with links. */
  showWords: (words: string, shown: ShownPart) => ReactNode;
  /** What stands below the statement of a part, such as a table. */
  showBelow: (shown: ShownPart) => ReactNode;
}

/** The answer as one text. Each statement shows what it rests on, and a mark when something is in doubt. */
export function AnswerText({ exchange, sourceOf, showWords, showBelow }: AnswerTextProps) {
  const words = (statement: Statement, isItem = false) => {
    const sources = sourcesOf(statement, sourceOf);
    return statement.map((part, at) => {
      const [lead, rest] = isItem && at === 0 ? splitLead(part.text) : ["", part.text];
      const source = sources[at];
      return (
        <Fragment key={at}>
          {at > 0 && " "}
          <Doubted part={part}>
            {lead && <b>{showWords(lead, { part, exchange })}</b>}
            {showWords(rest, { part, exchange })}
          </Doubted>
          {source && <SourceLabel source={source} quote={part.quote} />}
        </Fragment>
      );
    });
  };
  const below = (statement: Statement) =>
    statement.map((part, at) => <Fragment key={at}>{showBelow({ part, exchange })}</Fragment>);
  const doubts = doubtsOf(exchange.parts);
  return (
    <>
      {blocksOf(exchange.parts).map((block, at) => {
        if (block.form === "list") {
          return (
            <ul key={at}>
              {block.items.map((item, line) => (
                <li key={line}>
                  {words(item, true)}
                  {below(item)}
                </li>
              ))}
            </ul>
          );
        }
        if (block.form === "heading") return <h4 key={at}>{words(block.statement)}</h4>;
        return (
          <div key={at} className="paragraph">
            <p>{words(block.statement)}</p>
            {below(block.statement)}
          </div>
        );
      })}
      {doubts.length > 0 && (
        <small className="doubt" role="note" aria-label={texts().home.chat.inDoubt}>
          {doubts.map((doubt) => `${doubt}.`).join(" ")}
        </small>
      )}
    </>
  );
}

function Doubted({ part, children }: { part: AnswerPart; children: ReactNode }) {
  const doubts = doubtsOf([part]);
  if (doubts.length === 0) return children;
  return (
    <>
      <span className="doubted">{children}</span>
      <Help of={texts().home.chat.thisDoubt} sign="!">
        {doubts.join(". ")}
      </Help>
    </>
  );
}
