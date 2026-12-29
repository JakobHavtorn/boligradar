import { useId, useState, type FormEvent } from "react";

import type { Value } from "./api";
import { formatValue } from "./format";
import { useLabels, useLabelling, type LabelPart, type LabelQuestion } from "./labels";
import { useShortcuts } from "./shortcuts";
import { lowerFirst } from "./unknown";

interface Props {
  home: number;
  onBack: () => void;
  onNext: (home: number) => void;
}

/** A person says what the text and the photos state, to measure how often the model is right. */
export function LabelPage({ home, onBack, onNext }: Props) {
  const { data, error } = useLabels(home);
  useShortcuts({ Escape: onBack });
  const next = data?.next ?? null;
  return (
    <main className="house">
      <div className="row tools">
        <button className="first" onClick={onBack}>
          Back
        </button>
        {data && <small>{data.labelled === 1 ? "1 home" : `${data.labelled} homes`} labelled</small>}
        <button
          disabled={next === null}
          onClick={() => {
            if (next !== null) onNext(next);
          }}
        >
          Next home to label
        </button>
      </div>
      {error && <p role="alert">Cannot open this home. {error.message}</p>}
      {data && (
        <>
          <h1>Label {data.street}</h1>
          <p>
            Say only what the text states and what the photos show, also when you know better. With 10 homes
            that state a fact, Boligradar can say how often the model is right. What the model says appears
            after you save.
          </p>
          {data.parts.length === 0 && <p>This home has no text and no photos that a model has seen.</p>}
          {data.parts.map((part) => (
            <Part key={`${home} ${part.medium} ${part.version}`} home={home} part={part} />
          ))}
        </>
      )}
    </main>
  );
}

function Part({ home, part }: { home: number; part: LabelPart }) {
  const { medium, version, text, photos, questions, label } = part;
  const { mutate, isPending, error } = useLabelling(home);
  const [isEditing, setIsEditing] = useState(label === null);
  const title = medium === "text" ? "The text" : "The photos";
  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const typed = new FormData(event.currentTarget);
    const facts = Object.fromEntries(
      questions.map((one) => [one.key, valueOf(one, String(typed.get(one.key) ?? ""))]),
    );
    mutate(
      { medium, version, facts },
      {
        onSuccess: () => {
          setIsEditing(false);
        },
      },
    );
  };
  return (
    <section aria-label={title} className="label-part">
      <div>
        <h2>{title}</h2>
        {text !== null && (
          <p className="note-text" lang="da">
            {text}
          </p>
        )}
        <ul className="label-photos">
          {photos.map(({ path, caption }, index) => (
            <li key={index}>
              {path ? (
                <a href={path} target="_blank" rel="noreferrer">
                  <img src={path} alt={caption ?? `Number ${index + 1}`} />
                </a>
              ) : (
                <span className="unknown">The photo is gone</span>
              )}
              {caption && <small>{caption}</small>}
            </li>
          ))}
        </ul>
      </div>
      {isEditing ? (
        <form onSubmit={onSubmit}>
          <h2>What {medium === "text" ? "it states" : "they show"}</h2>
          {questions.map((one) => (
            <Question key={one.key} question={one} medium={medium} value={label?.[one.key] ?? null} />
          ))}
          <button disabled={isPending}>Save this label</button>
          {error && <p role="alert">{error.message}</p>}
        </form>
      ) : (
        <Compared
          part={part}
          onEdit={() => {
            setIsEditing(true);
          }}
        />
      )}
    </section>
  );
}

const NOTHING = { text: "The text does not say", photos: "No photo shows it" };

function Question(props: { question: LabelQuestion; medium: LabelPart["medium"]; value: Value | null }) {
  const { question, medium, value } = props;
  const { key, label, ask, kind, options, can_be_no: canBeNo } = question;
  const help = useId();
  const choices =
    kind === "yes_no"
      ? [{ value: "yes", name: "Yes" }, ...(canBeNo ? [{ value: "no", name: "No" }] : [])]
      : options.map((one) => ({
          value: one.value,
          name: one.meaning ? `${one.value}: ${one.meaning}` : one.value,
        }));
  const known = value === true ? "yes" : value === false ? "no" : String(value ?? "");
  return (
    <div className="label-question">
      <label>
        {label}
        {kind === "year" || kind === "count" ? (
          <input
            name={key}
            type="number"
            min={0}
            defaultValue={known}
            placeholder={NOTHING[medium]}
            aria-describedby={help}
          />
        ) : (
          <select name={key} defaultValue={known} aria-describedby={help}>
            <option value="">{NOTHING[medium]}</option>
            {choices.map((one) => (
              <option key={one.value} value={one.value}>
                {one.name}
              </option>
            ))}
          </select>
        )}
      </label>
      <small id={help}>{ask}</small>
    </div>
  );
}

function valueOf({ kind }: LabelQuestion, typed: string): Value | null {
  if (typed === "") return null;
  if (kind === "yes_no") return typed === "yes";
  return kind === "category" ? typed : Number(typed);
}

/** What the person says beside what the model says, for each fact that one of them states. */
function Compared({ part, onEdit }: { part: LabelPart; onEdit: () => void }) {
  const { questions, medium } = part;
  const [label, model] = [part.label ?? {}, part.model ?? {}];
  const show = (kind: LabelQuestion["kind"], value: Value | null | undefined) =>
    value === null || value === undefined ? (
      <span className="unknown">not stated</span>
    ) : (
      formatValue({ unit: kind === "year" ? "year" : "" }, value)
    );
  const stated = questions.filter(({ key }) => (label[key] ?? model[key] ?? null) !== null);
  const others = questions.filter((one) => !stated.includes(one));
  return (
    <div>
      <h2>You and the model</h2>
      <table className="lines">
        <thead>
          <tr>
            <th scope="col">Fact</th>
            <th scope="col">You</th>
            <th scope="col">Model</th>
          </tr>
        </thead>
        <tbody>
          {stated.map(({ key, kind, label: name }) => (
            <tr key={key}>
              <th scope="row">{name}</th>
              <td>{show(kind, label[key])}</td>
              <td>
                {show(kind, model[key])}
                {(label[key] ?? null) !== (model[key] ?? null) && <small> Different</small>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {others.length > 0 && (
        <p>
          <span className="unknown">{NOTHING[medium]}, and the model agrees:</span>{" "}
          {others.map(({ label: name }) => lowerFirst(name)).join(", ")}.
        </p>
      )}
      <button onClick={onEdit}>Change this label</button>
    </div>
  );
}
