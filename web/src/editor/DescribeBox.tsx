import { useMutation } from "@tanstack/react-query";
import { useState } from "react";

import { send, type Field, type Search } from "../api";
import { useModel } from "../model";
import { useOwnQuestions } from "../ownQuestions";
import { describeLimit, describeWish } from "../summary";
import { texts } from "../texts";
import { upperFirst } from "../unknown";
import { withWishes } from "../wishes";
import type { Suggestion, SuggestionsView } from "../server";

export type { Suggestion } from "../server";

export type Suggestions = SuggestionsView;

interface Props {
  search: Search;
  fields: Map<string, Field>;
  onChange: (search: Search) => void;
}

/** Turns a description into limits and wishes. Nothing changes until the user ticks and adds them. */
export function DescribeBox({ search, fields, onChange }: Props) {
  const { data: model } = useModel();
  const said = texts().editor.describe;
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
    <section className="describe" aria-label={said.section}>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          if (text.trim() && !isPending) mutate();
        }}
      >
        <textarea
          rows={2}
          aria-label={said.label}
          placeholder={said.placeholder}
          value={text}
          disabled={!model.is_on}
          onChange={(event) => {
            setText(event.target.value);
          }}
        />
        <button disabled={!model.is_on || isPending}>{said.suggest}</button>
      </form>
      <small>
        {model.is_on
          ? said.goesTo(model.account?.provider ?? said.theModel)
          : said.off}
      </small>
      {isPending && <p role="status">{said.reads}</p>}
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
  const said = texts().editor.describe;
  return (
    <div className="suggestions">
      <p role="status">
        {suggestions.length === 0 ? said.none : said.tick}
        {refused > 0 && said.refused(refused)}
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
          <strong>{one.limit ? said.mustHave : said.niceToHave}</strong>{" "}
          {upperFirst(
            (one.limit && describeLimit(one.limit, fields)) ??
              (one.wish && describeWish(one.wish, fields)) ??
              "",
          )}{" "}
          <small>
            {said.forWords(one.words)}
            {one.has_own_number && said.ownNumber}
            {search.wishes.some((wish) => wish.field === one.wish?.field) && said.replaces}
          </small>
        </label>
      ))}
      {suggestions.length > 0 && (
        <p className="row">
          <button className="primary" disabled={ticked.length === 0} onClick={onAdd}>
            {said.add(ticked.length)}
          </button>
          <button
            onClick={() => {
              onTick(suggestions);
            }}
          >
            {said.tickAll}
          </button>
        </p>
      )}
      {others.length > 0 && <h3>{said.noValue}</h3>}
      {others.map(({ words, name, question }) => (
        <p key={words} className="row">
          <span>“{words}”</span>
          {name && question && questions.some((one) => one.text === question) ? (
            <small>{said.youAsk(name)}</small>
          ) : (
            name &&
            question && (
              <button
                onClick={() => {
                  ask.mutate({ name: name.slice(0, 40), text: question });
                }}
              >
                {said.askEvery(question)}
              </button>
            )
          )}
        </p>
      ))}
      {ask.error && <p role="alert">{ask.error.message}</p>}
      {left.length > 0 && <h3>{said.setYourself}</h3>}
      {left.map(({ words, about }) => (
        <p key={words}>
          {said.use(words, said.topics[about])}
        </p>
      ))}
    </div>
  );
}
