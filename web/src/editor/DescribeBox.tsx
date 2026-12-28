import { useMutation } from "@tanstack/react-query";
import { useState } from "react";

import { send, type Field, type Limit, type Search, type Wish } from "../api";
import { useModel } from "../model";
import { useOwnQuestions } from "../ownQuestions";
import { describeLimit, describeWish } from "../summary";
import { upperFirst } from "../unknown";
import { withWishes } from "../wishes";

/** A limit or a wish that the model proposes. Our code has checked that a search can use it. */
export interface Suggestion {
  /** The part of the text that asks for it. */
  words: string;
  limit: Limit | null;
  wish: Wish | null;
  /** Whether the model chose a number that the text does not give. */
  has_own_number: boolean;
}

export interface Suggestions {
  suggestions: Suggestion[];
  not_expressible: { words: string; name: string | null; question: string | null }[];
  left_to_user: { words: string; about: keyof typeof TOPICS }[];
  /** How many did not pass the check. */
  refused: number;
}

const TOPICS = {
  region: "Regions",
  place_or_trip: "Travel",
  home_type: "the types at the top",
  budget: "Budget",
};

interface Props {
  search: Search;
  fields: Map<string, Field>;
  onChange: (search: Search) => void;
}

/** Turns a description into limits and wishes. Nothing changes until the user ticks and adds them. */
export function DescribeBox({ search, fields, onChange }: Props) {
  const { data: model } = useModel();
  const [text, setText] = useState("");
  const [ticked, setTicked] = useState<Suggestion[]>([]);
  const { data, error, isPending, mutate, reset } = useMutation({
    mutationFn: () =>
      send<Suggestions>("/api/suggestions", "POST", { text, must: search.must, wishes: search.wishes }),
    onSuccess: () => {
      setTicked([]);
    },
  });
  if (!model) return null;
  const add = () => {
    const limits = ticked.flatMap((one) => one.limit ?? []);
    const wishes = ticked.flatMap((one) => one.wish ?? []);
    const kept = search.wishes.filter((old) => !wishes.some((one) => one.field === old.field));
    onChange(withWishes({ ...search, must: [...search.must, ...limits] }, [...kept, ...wishes]));
    reset();
    setText("");
  };
  return (
    <section className="describe" aria-label="Describe the home">
      <form
        onSubmit={(event) => {
          event.preventDefault();
          if (text.trim() && !isPending) mutate();
        }}
      >
        <textarea
          rows={2}
          aria-label="Describe the home that you look for"
          placeholder="A quiet house of at least 120 m², close to a station, with a garden in the sun"
          value={text}
          disabled={!model.is_on}
          onChange={(event) => {
            setText(event.target.value);
          }}
        />
        <button disabled={!model.is_on || isPending}>Suggest limits and wishes</button>
      </form>
      <small>
        {model.is_on
          ? `Your text, and the limits and wishes of this search, go to ${model.account?.provider ?? "the model"}. Your budget, regions and places do not.`
          : "The model is off. Switch it on under Model, at the top."}
      </small>
      {isPending && <p role="status">The model reads your text.</p>}
      {error && <p role="alert">{error.message}</p>}
      {data && (
        <Found found={data} search={search} fields={fields} ticked={ticked} onTick={setTicked} onAdd={add} />
      )}
    </section>
  );
}

interface FoundProps {
  found: Suggestions;
  search: Search;
  fields: Map<string, Field>;
  ticked: Suggestion[];
  onTick: (ticked: Suggestion[]) => void;
  onAdd: () => void;
}

function Found({ found, search, fields, ticked, onTick, onAdd }: FoundProps) {
  const { suggestions, not_expressible: others, left_to_user: left, refused } = found;
  const { questions, add: ask } = useOwnQuestions();
  return (
    <div className="suggestions">
      <p role="status">
        {suggestions.length === 0 ? "No new limits or wishes." : "Tick what you want to add."}
        {refused > 0 && ` ${refused} did not pass our check, so they are not here.`}
      </p>
      {suggestions.map((one, index) => (
        <label key={index}>
          <input
            type="checkbox"
            checked={ticked.includes(one)}
            onChange={() => {
              onTick(ticked.includes(one) ? ticked.filter((other) => other !== one) : [...ticked, one]);
            }}
          />{" "}
          <strong>{one.limit ? "Must have" : "Nice to have"}</strong>{" "}
          {upperFirst(
            (one.limit && describeLimit(one.limit, fields)) ??
              (one.wish && describeWish(one.wish, fields)) ??
              "",
          )}{" "}
          <small>
            for “{one.words}”{one.has_own_number && ". The model chose the number"}
            {search.wishes.some((wish) => wish.field === one.wish?.field) && ". It replaces your wish of now"}
          </small>
        </label>
      ))}
      {suggestions.length > 0 && (
        <p className="row">
          <button className="primary" disabled={ticked.length === 0} onClick={onAdd}>
            Add {ticked.length} to the search
          </button>
          <button
            onClick={() => {
              onTick(suggestions);
            }}
          >
            Tick all
          </button>
        </p>
      )}
      {others.length > 0 && <h3>No value of a home says this</h3>}
      {others.map(({ words, name, question }) => (
        <p key={words} className="row">
          <span>“{words}”</span>
          {name && question && questions.some((one) => one.text === question) ? (
            <small>You ask this of every home, as {name}.</small>
          ) : (
            name &&
            question && (
              <button
                onClick={() => {
                  ask.mutate({ name: name.slice(0, 40), text: question });
                }}
              >
                Ask every home: {question}
              </button>
            )
          )}
        </p>
      ))}
      {ask.error && <p role="alert">{ask.error.message}</p>}
      {left.length > 0 && <h3>Set this yourself</h3>}
      {left.map(({ words, about }) => (
        <p key={words}>
          “{words}”: use {TOPICS[about]}
        </p>
      ))}
    </div>
  );
}
