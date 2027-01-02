import { useId, useState, type ReactNode, type SubmitEvent } from "react";

import { useAssessments, useCatalogue, type Assessment, type House, type Opinion } from "./api";
import { keepMyName, readMyName } from "./assessments";
import { Choice } from "./Choice";
import { formatDate } from "./format";
import { texts } from "./texts";
import { upperFirst } from "./unknown";

const NOTHING: Opinion = { rating: null, text: "" };

/** What people think of a home. Each assessment has the name of its writer, and one person can write several. */
export function AssessmentSection({ search, house }: { search: number; house: House }) {
  const { add, change, remove } = useAssessments(search, house.id);
  const { data: catalogue } = useCatalogue();
  const [person, setPerson] = useState(readMyName);
  const [changing, setChanging] = useState<string>();
  const names = useId();
  const known = new Set([...(catalogue?.people ?? []), ...house.assessments.map((one) => one.person)]);
  const error = add.error ?? change.error ?? remove.error;
  return (
    <>
      {house.assessments.length === 0 && <p>{texts().home.assessment.nobody}</p>}
      {house.assessments.length > 0 && (
        <ul className="assessments">
          {house.assessments.map((one) => (
            <li key={one.id}>
              {changing === one.id ? (
                <OpinionForm
                  first={one}
                  action={texts().home.assessment.save}
                  onDone={(opinion) => {
                    change.mutate({ id: one.id, ...opinion });
                    setChanging(undefined);
                  }}
                  onCancel={() => {
                    setChanging(undefined);
                  }}
                />
              ) : (
                <Written
                  one={one}
                  onChange={() => {
                    setChanging(one.id);
                  }}
                  onRemove={() => {
                    if (window.confirm(texts().home.assessment.askRemove(one.person))) remove.mutate(one.id);
                  }}
                />
              )}
            </li>
          ))}
        </ul>
      )}
      <OpinionForm
        key={house.assessments.length}
        first={NOTHING}
        action={texts().home.assessment.add}
        isReady={person.trim() !== ""}
        onDone={(opinion) => {
          keepMyName(person.trim());
          add.mutate({ person: person.trim(), ...opinion });
        }}
      >
        <label>
          {texts().home.assessment.yourName}
          <input
            type="text"
            list={names}
            maxLength={40}
            value={person}
            onChange={(event) => {
              setPerson(event.target.value);
            }}
          />
        </label>
        <datalist id={names}>
          {[...known].map((name) => (
            <option key={name} value={name} />
          ))}
        </datalist>
      </OpinionForm>
      {error && <p role="alert">{texts().home.assessment.cannotStore(error.message)}</p>}
    </>
  );
}

function Written({
  one,
  onChange,
  onRemove,
}: {
  one: Assessment;
  onChange: () => void;
  onRemove: () => void;
}) {
  const { person, rating, text, written, changed } = one;
  const words = texts().home.assessment;
  const ratings = texts().home.ratings;
  const what = words.what(person, written ? formatDate(written) : "");
  return (
    <article aria-label={upperFirst(what)}>
      <p className="row">
        <b>{person}</b>
        {rating !== null && <span className={`tag rated-${rating}`}>{ratings[rating]}</span>}
        <small>
          {written && formatDate(written)}
          {changed && words.changed(formatDate(changed))}
        </small>
        <button className="link" aria-label={`${words.change} ${what}`} onClick={onChange}>
          {words.change}
        </button>
        <button className="link" aria-label={`${words.remove} ${what}`} onClick={onRemove}>
          {words.remove}
        </button>
      </p>
      {text && <p className="written">{text}</p>}
    </article>
  );
}

interface FormProps {
  first: Opinion;
  action: string;
  /** Whether what the children ask for is there. */
  isReady?: boolean;
  onDone: (opinion: Opinion) => void;
  onCancel?: () => void;
  children?: ReactNode;
}

function OpinionForm({ first, action, isReady = true, onDone, onCancel, children }: FormProps) {
  const [rating, setRating] = useState(first.rating);
  const [text, setText] = useState(first.text);
  const saysSomething = rating !== null || text.trim() !== "";
  const words = texts().home.assessment;
  const options = texts().home.ratings.map((name, value) => ({ value, label: name, content: name }));
  const submit = (event: SubmitEvent) => {
    event.preventDefault();
    if (isReady && saysSomething) onDone({ rating, text: text.trim() });
  };
  return (
    <form className="opinion" onSubmit={submit}>
      <div className="row">
        {children}
        <Choice
          label={words.doWeWant}
          className="buttons"
          options={options}
          value={rating}
          onChange={(value) => {
            setRating(value === rating ? null : value);
          }}
        />
      </div>
      <textarea
        aria-label={words.thoughts}
        placeholder={words.thoughtsPlaceholder}
        rows={2}
        value={text}
        onChange={(event) => {
          setText(event.target.value);
        }}
      />
      <div className="row">
        <button disabled={!isReady || !saysSomething}>{action}</button>
        {onCancel && (
          <button type="button" className="link" onClick={onCancel}>
            {words.cancel}
          </button>
        )}
      </div>
    </form>
  );
}
