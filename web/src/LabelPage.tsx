import { useId, useState, type FormEvent } from "react";
import { write } from "./texts";

import type { Value } from "./api";
import { formatValue } from "./format";
import { useLabels, useLabelling, type LabelPart, type LabelQuestion } from "./labels";
import { useShortcuts } from "./shortcuts";
import { texts } from "./texts";
import { lowerFirst } from "./unknown";

interface Props {
  home: number;
  onBack: () => void;
  onNext: (home: number) => void;
}

/** A person says what the texts, the photos and the findings together state, to measure how often the model is right. */
export function LabelPage({ home, onBack, onNext }: Props) {
  const { data, error } = useLabels(home);
  useShortcuts({ Escape: onBack });
  const said = texts().label;
  const next = data?.next ?? null;
  return (
    <main className="house">
      <div className="row tools">
        <button className="first" onClick={onBack}>
          {said.back}
        </button>
        {data && <small>{said.labelled(data.labelled)}</small>}
        <button
          disabled={next === null}
          onClick={() => {
            if (next !== null) onNext(next);
          }}
        >
          {said.next}
        </button>
      </div>
      {error && <p role="alert">{said.cannotOpen(error.message)}</p>}
      {data && (
        <>
          <h1>{said.title(data.street)}</h1>
          <p>{said.text}</p>
          {data.has_old_label && <p role="note">{said.oldLabel}</p>}
          {data.parts.length === 0 && <p>{said.noParts}</p>}
          {data.parts.map((part) => (
            <Part key={`${home} ${part.medium} ${part.version}`} home={home} part={part} />
          ))}
        </>
      )}
    </main>
  );
}

function Part({ home, part }: { home: number; part: LabelPart }) {
  const { medium, version, texts: homeTexts, photos, findings, questions, label } = part;
  const { mutate, isPending, error } = useLabelling(home);
  const [isEditing, setIsEditing] = useState(label === null);
  const said = texts().label;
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
    <section aria-label={said.partTitle} className="label-part">
      <div>
        <h2>{said.partTitle}</h2>
        {homeTexts.map((one) => (
          <p key={one.id} className="note-text" lang="da">
            {one.text}
          </p>
        ))}
        <ul className="label-photos">
          {photos.map(({ path, caption }, index) => (
            <li key={index}>
              {path ? (
                <a href={path} target="_blank" rel="noreferrer">
                  <img src={path} alt={caption ?? said.photo(index + 1)} />
                </a>
              ) : (
                <span className="unknown">{said.photoGone}</span>
              )}
              {caption && <small>{caption}</small>}
            </li>
          ))}
        </ul>
        {findings.length > 0 && (
          <details>
            <summary>{said.findingsTitle}</summary>
            <ul className="label-findings">
              {findings.map((one) => (
                <li key={one.id} lang="da">
                  <b>{one.about}</b> ({one.grade ?? "—"}, {said.page(one.page)})
                </li>
              ))}
            </ul>
          </details>
        )}
      </div>
      {isEditing ? (
        <form onSubmit={onSubmit}>
          <h2>{said.whatPart}</h2>
          {questions.map((one) => (
            <Question key={one.key} question={one} value={label?.[one.key] ?? null} />
          ))}
          <button disabled={isPending}>{said.save}</button>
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

const notSay = () => texts().label.notSay;

function Question(props: { question: LabelQuestion; value: Value | null }) {
  const { question, value } = props;
  const { key, label, ask, kind, options, can_be_no: canBeNo } = question;
  const help = useId();
  const said = texts();
  const choices =
    kind === "yes_no"
      ? [{ value: "yes", name: said.yes }, ...(canBeNo ? [{ value: "no", name: said.no }] : [])]
      : options.map((one) => ({
          value: one.value,
          name: one.meaning ? `${one.value}: ${one.meaning}` : one.value,
        }));
  const known = value === true ? "yes" : value === false ? "no" : String(value ?? "");
  return (
    <div className="label-question">
      <label>
        {write(label)}
        {kind === "year" || kind === "count" ? (
          <input
            name={key}
            type="number"
            min={0}
            defaultValue={known}
            placeholder={notSay()}
            aria-describedby={help}
          />
        ) : (
          <select name={key} defaultValue={known} aria-describedby={help}>
            <option value="">{notSay()}</option>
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
  const { questions } = part;
  const [label, model] = [part.label ?? {}, part.model ?? {}];
  const said = texts().label;
  const show = (kind: LabelQuestion["kind"], value: Value | null | undefined) =>
    value === null || value === undefined ? (
      <span className="unknown">{said.notStated}</span>
    ) : (
      formatValue({ unit: kind === "year" ? "year" : "" }, value)
    );
  const stated = questions.filter(({ key }) => (label[key] ?? model[key] ?? null) !== null);
  const others = questions.filter((one) => !stated.includes(one));
  return (
    <div>
      <h2>{said.youAndModel}</h2>
      <table className="lines">
        <thead>
          <tr>
            <th scope="col">{said.fact}</th>
            <th scope="col">{said.you}</th>
            <th scope="col">{said.model}</th>
          </tr>
        </thead>
        <tbody>
          {stated.map(({ key, kind, label: name }) => (
            <tr key={key}>
              <th scope="row">{write(name)}</th>
              <td>{show(kind, label[key])}</td>
              <td>
                {show(kind, model[key])}
                {(label[key] ?? null) !== (model[key] ?? null) && <small> {said.different}</small>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {others.length > 0 && (
        <p>
          <span className="unknown">
            {said.agrees(notSay(), others.map(({ label: name }) => lowerFirst(write(name))).join(", "))}
          </span>
        </p>
      )}
      <button onClick={onEdit}>{said.change}</button>
    </div>
  );
}
