import { useEffect, useRef, useState, type FormEvent } from "react";
import { texts, write } from "../texts";

import type { Search } from "../api";
import { useModel } from "../model";
import { useOwnQuestions, useSimilarFields, type OwnQuestion } from "../ownQuestions";
import { useSearches } from "../searches";
import { useDebounced } from "../useDebounced";
import { RemoveButton } from "./RemoveButton";
import { Section } from "./Section";

/** The questions that the household asks of every home. Each answer is a field of all searches. */
export function OwnQuestionSection() {
  const { data: model } = useModel();
  const { questions, add, remove } = useOwnQuestions();
  const { data: searches = [] } = useSearches();
  const [isAdding, setIsAdding] = useState(false);
  const button = useRef<HTMLButtonElement>(null);
  const said = texts().editor.own;
  const close = () => {
    setIsAdding(false);
    add.reset();
    button.current?.focus();
  };
  return (
    <Section
      title={said.title}
      text={said.text}
      action={
        <button
          ref={button}
          aria-expanded={isAdding}
          onClick={() => {
            if (isAdding) close();
            else setIsAdding(true);
          }}
        >
          {said.add}
        </button>
      }
    >
      <div className="boxes">
        {questions.map((question) => (
          <QuestionBox
            key={question.key}
            question={question}
            usedBy={searches.filter((one) => uses(one.search, question.key)).map((one) => one.search.name)}
            onRemove={() => {
              remove.mutate(question.key);
              button.current?.focus();
            }}
          />
        ))}
        {isAdding && (
          <NewQuestionBox
            error={add.error?.message}
            onCancel={close}
            onAdd={(question) => {
              add.mutate(question, { onSuccess: close });
            }}
          />
        )}
      </div>
      {remove.error && <p role="alert">{remove.error.message}</p>}
      {model?.is_on === false && (questions.length > 0 || isAdding) && (
        <p>
          <small>{said.off}</small>
        </p>
      )}
    </Section>
  );
}

const uses = (search: Search, key: string) =>
  search.sort.field === key || [...search.must, ...search.wishes].some((one) => one.field === key);

interface BoxProps {
  question: OwnQuestion;
  usedBy: string[];
  onRemove: () => void;
}

function QuestionBox({ question, usedBy, onRemove }: BoxProps) {
  const { name, text, yes, no, not_stated: notStated, waiting } = question;
  const [isAsking, setIsAsking] = useState(false);
  const keep = useRef<HTMLButtonElement>(null);
  const said = texts().editor.own;
  useEffect(() => {
    if (isAsking) keep.current?.focus();
  }, [isAsking]);
  return (
    <div className="box" role="group" aria-label={said.question(write(name))}>
      <div className="row">
        <strong>{write(name)}</strong>
        <RemoveButton
          label={said.removeQuestion(write(name))}
          onRemove={() => {
            if (usedBy.length > 0) setIsAsking(true);
            else onRemove();
          }}
        />
      </div>
      <span>{text}</span>
      <small>
        {said.answers(yes, no, notStated)}
        {waiting > 0 && said.waits(waiting)}
      </small>
      {isAsking && (
        <div role="alertdialog" aria-label={said.removeName(write(name))}>
          <p>
            {usedBy.length === 1 ? said.usesOne : said.usesMany}: {usedBy.join(", ")}. {said.lose.trim()}
          </p>
          <div className="row">
            <button onClick={onRemove}>{said.removeIt}</button>
            <button
              ref={keep}
              onClick={() => {
                setIsAsking(false);
              }}
            >
              {said.keepIt}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

interface NewProps {
  error: string | undefined;
  onAdd: (question: { name: string; text: string }) => void;
  onCancel: () => void;
}

function NewQuestionBox({ error, onAdd, onCancel }: NewProps) {
  const [text, setText] = useState("");
  const similar = useSimilarFields(useDebounced(text.trim(), 300));
  const first = useRef<HTMLInputElement>(null);
  const said = texts().editor.own;
  useEffect(() => {
    first.current?.focus();
  }, []);
  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const name = String(new FormData(event.currentTarget).get("name")).trim();
    onAdd({ name, text: text.trim() });
  };
  return (
    <form className="box new-question-box" aria-label={said.new} onSubmit={onSubmit}>
      <div className="row">
        <input
          type="text"
          ref={first}
          required
          minLength={5}
          maxLength={200}
          aria-label={said.label}
          placeholder={said.placeholder}
          value={text}
          onChange={(event) => {
            setText(event.target.value);
          }}
        />
        <RemoveButton label={said.doNot} onRemove={onCancel} />
      </div>
      <input
        type="text"
        name="name"
        required
        maxLength={40}
        aria-label={said.nameLabel}
        placeholder={said.namePlaceholder}
      />
      {similar.length > 0 && <small role="status">{said.has(similar.map(write).join(", "))}</small>}
      {error && <small role="alert">{error}</small>}
      <button>{said.askEvery}</button>
    </form>
  );
}
