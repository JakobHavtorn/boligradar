import { useId, useState, type ReactNode, type SubmitEvent } from "react";

import { useAssessments, useCatalogue, type Assessment, type House, type Opinion } from "./api";
import { keepMyName, RATING_NAMES, readMyName } from "./assessments";
import { Choice } from "./Choice";
import { formatDate } from "./format";
import { upperFirst } from "./unknown";

const OPTIONS = RATING_NAMES.map((name, value) => ({ value, label: name, content: name }));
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
      {house.assessments.length === 0 && <p>Nobody has assessed this home yet.</p>}
      {house.assessments.length > 0 && (
        <ul className="assessments">
          {house.assessments.map((one) => (
            <li key={one.id}>
              {changing === one.id ? (
                <OpinionForm
                  first={one}
                  action="Save"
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
                    if (window.confirm(`Remove this assessment by ${one.person}?`)) remove.mutate(one.id);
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
        action="Add assessment"
        isReady={person.trim() !== ""}
        onDone={(opinion) => {
          keepMyName(person.trim());
          add.mutate({ person: person.trim(), ...opinion });
        }}
      >
        <label>
          Your name{" "}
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
      {error && <p role="alert">Cannot store the assessment. {error.message}</p>}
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
  const what = `the assessment by ${person}${written ? ` of ${formatDate(written)}` : ""}`;
  return (
    <article aria-label={upperFirst(what)}>
      <p className="row">
        <b>{person}</b>
        {rating !== null && <span className={`tag rated-${rating}`}>{RATING_NAMES[rating]}</span>}
        <small>
          {written && formatDate(written)}
          {changed && `, changed ${formatDate(changed)}`}
        </small>
        <button className="link" aria-label={`Change ${what}`} onClick={onChange}>
          Change
        </button>
        <button className="link" aria-label={`Remove ${what}`} onClick={onRemove}>
          Remove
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
  const submit = (event: SubmitEvent) => {
    event.preventDefault();
    if (isReady && saysSomething) onDone({ rating, text: text.trim() });
  };
  return (
    <form className="opinion" onSubmit={submit}>
      <div className="row">
        {children}
        <Choice
          label="Do we want this home?"
          className="buttons"
          options={OPTIONS}
          value={rating}
          onChange={(value) => {
            setRating(value === rating ? null : value);
          }}
        />
      </div>
      <textarea
        aria-label="What do you think?"
        placeholder="What do you think of it?"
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
            Cancel
          </button>
        )}
      </div>
    </form>
  );
}
