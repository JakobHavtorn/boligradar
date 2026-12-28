import { useEffect, useRef, useState, type FormEvent } from "react";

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
  const close = () => {
    setIsAdding(false);
    add.reset();
    button.current?.focus();
  };
  return (
    <Section
      title="Your own questions"
      text="For all searches. A model answers yes or no from the text of each home, and you can use the answer as a limit or a wish."
      action={
        <button
          ref={button}
          aria-expanded={isAdding}
          onClick={() => {
            if (isAdding) close();
            else setIsAdding(true);
          }}
        >
          Add a question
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
          <small>
            No model is on, so these questions get no answers. Press Model at the top to choose one.
          </small>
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
  useEffect(() => {
    if (isAsking) keep.current?.focus();
  }, [isAsking]);
  return (
    <div className="box" role="group" aria-label={`Question: ${name}`}>
      <div className="row">
        <strong>{name}</strong>
        <RemoveButton
          label={`Remove the question ${name}`}
          onRemove={() => {
            if (usedBy.length > 0) setIsAsking(true);
            else onRemove();
          }}
        />
      </div>
      <span>{text}</span>
      <small>
        Yes for {yes}, no for {no}, not stated for {notStated}
        {waiting > 0 && `. ${waiting} ${waiting === 1 ? "home waits" : "homes wait"} for a reading`}
      </small>
      {isAsking && (
        <div role="alertdialog" aria-label={`Remove ${name}`}>
          <p>
            {usedBy.length === 1 ? "This search uses it" : "These searches use it"}: {usedBy.join(", ")}. They
            lose their limits and wishes for it.
          </p>
          <div className="row">
            <button onClick={onRemove}>Remove it</button>
            <button
              ref={keep}
              onClick={() => {
                setIsAsking(false);
              }}
            >
              Keep it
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
  useEffect(() => {
    first.current?.focus();
  }, []);
  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const name = String(new FormData(event.currentTarget).get("name")).trim();
    onAdd({ name, text: text.trim() });
  };
  return (
    <form className="box new-question-box" aria-label="New question" onSubmit={onSubmit}>
      <div className="row">
        <input
          type="text"
          ref={first}
          required
          minLength={5}
          maxLength={200}
          aria-label="A question with the answer yes or no"
          placeholder="Is there room for a cargo bike?"
          value={text}
          onChange={(event) => {
            setText(event.target.value);
          }}
        />
        <RemoveButton label="Do not add this question" onRemove={onCancel} />
      </div>
      <input
        type="text"
        name="name"
        required
        maxLength={40}
        aria-label="A short name for the answer"
        placeholder="A short name, such as Cargo bike"
      />
      {similar.length > 0 && (
        <small role="status">
          Boligradar already has: {similar.join(", ")}. Use that if it tells you the same.
        </small>
      )}
      {error && <small role="alert">{error}</small>}
      <button>Ask every home</button>
    </form>
  );
}
