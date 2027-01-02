import { useState } from "react";

import { Dialog } from "./Dialog";
import { formatDate, formatMoment } from "./format";
import { useKeyChange, useKeys, type Key, type KeyState } from "./keys";
import { texts } from "./texts";

/** The name of each state of a key, and what the service says about a test. */
const statesOf = () => {
  const said = texts().windows.keys.states;
  const states: Record<KeyState, string> = { ...said };
  return { states, results: { ...states, unknown: texts().windows.keys.noAnswer } as Record<KeyState, string> };
};

/** Shows each key that Boligradar can use, and adds, tests and removes them. */
export function KeysDialog({ onClose }: { onClose: () => void }) {
  const { data: keys, error } = useKeys();
  const said = texts().windows.keys;
  return (
    <Dialog onClose={onClose} aria-labelledby="keys-title" className="keys">
      <h2 id="keys-title">{said.title}</h2>
      <p>{said.intro}</p>
      {error && <p role="alert">{error.message}</p>}
      {keys?.map((key) => (
        <OneKey key={key.id} one={key} />
      ))}
      <form method="dialog">
        <button>{texts().windows.close}</button>
      </form>
    </Dialog>
  );
}

function OneKey({ one }: { one: Key }) {
  const change = useKeyChange(one.id);
  const [isReplacing, setIsReplacing] = useState(false);
  const said = texts().windows.keys;
  const { results } = statesOf();
  const has = one.state !== "missing";
  const isTested = change.isSuccess && !change.isPending && change.variables.path === "/test";
  return (
    <section aria-label={one.name}>
      <h3>
        {one.name} <span className={`key-state ${one.state}`}>{stateOf(one)}</span>
      </h3>
      <p>
        <b>{said.without}</b> {one.without}
      </p>
      {has && <Facts one={one} />}
      {one.new && <NewOne one={one} change={change} />}
      {has && (
        <div className="row">
          <button
            disabled={change.isPending}
            onClick={() => {
              change.mutate({ path: "/test", method: "POST" });
            }}
          >
            {said.test}
          </button>
          {isTested && (
            <span role="status">
              {one.new ? said.newKey(results[one.new.state]) : results[one.state]}
            </span>
          )}
          {!isReplacing && (
            <button
              onClick={() => {
                setIsReplacing(true);
              }}
            >
              {said.replace}
            </button>
          )}
          <button
            disabled={change.isPending}
            onClick={() => {
              if (!window.confirm(said.confirmRemove(one.name))) return;
              change.mutate({ method: "DELETE" });
            }}
          >
            {said.remove}
          </button>
          <a href={one.account_url} target="_blank" rel="noreferrer">
            {said.account(one.name)}
          </a>
        </div>
      )}
      {(!has || isReplacing) && (
        <AddKey
          one={one}
          change={change}
          onAdded={() => {
            setIsReplacing(false);
          }}
        />
      )}
      {change.error && <p role="alert">{change.error.message}</p>}
    </section>
  );
}

type Change = ReturnType<typeof useKeyChange>;

const stateOf = (one: Key) => {
  const { states } = statesOf();
  return one.state === "works" && one.is_ending ? texts().windows.keys.endsSoon : states[one.state];
};

function Facts({ one }: { one: Key }) {
  const change = useKeyChange(one.id);
  const [made, setMade] = useState("");
  const said = texts().windows.keys.facts;
  return (
    <dl>
      <div>
        <dt>{said.key}</dt>
        <dd>{one.tail ? said.tail(one.tail) : said.tooShort}</dd>
      </div>
      <div>
        <dt>{said.added}</dt>
        <dd>{one.added ? formatMoment(one.added) : said.notKnown}</dd>
      </div>
      <div>
        <dt>{said.lastWorked}</dt>
        <dd>{one.worked ? formatMoment(one.worked) : said.notKnown}</dd>
      </div>
      <div>
        <dt>{said.ends}</dt>
        <dd>
          {one.ends ? formatDate(one.ends) : said.notKnown}
          {one.asks_made && !one.made && (
            <form
              className="row"
              onSubmit={(event) => {
                event.preventDefault();
                change.mutate({ path: "/made", method: "PUT", body: { made } });
              }}
            >
              <label>
                {said.whenMade}{" "}
                <input
                  type="date"
                  required
                  max={today()}
                  value={made}
                  onChange={(event) => {
                    setMade(event.target.value);
                  }}
                />
              </label>
              <button disabled={change.isPending || !made}>{said.save}</button>
            </form>
          )}
          {change.error && <span role="alert"> {change.error.message}</span>}
        </dd>
      </div>
    </dl>
  );
}

/** A key that waits to replace the one in use. */
function NewOne({ one, change }: { one: Key; change: Change }) {
  if (!one.new) return null;
  const said = texts().windows.keys.newOne;
  return (
    <div className="new-key">
      <p>
        <b>{said.head(one.new.tail)}</b> {said.replaces}{" "}
        {one.new.state === "unknown" ? said.notChecked : said.notAccepted} {one.wait}
      </p>
      <div className="row">
        <button
          disabled={change.isPending}
          onClick={() => {
            change.mutate({ path: "/new", method: "POST" });
          }}
        >
          {said.useAnyway}
        </button>
        <button
          disabled={change.isPending}
          onClick={() => {
            change.mutate({ path: "/new", method: "DELETE" });
          }}
        >
          {said.keepOld}
        </button>
      </div>
    </div>
  );
}

function AddKey({ one, change, onAdded }: { one: Key; change: Change; onAdded: () => void }) {
  const [key, setKey] = useState("");
  const [made, setMade] = useState(today());
  const said = texts().windows.keys.add;
  return (
    <form
      className="add-key"
      onSubmit={(event) => {
        event.preventDefault();
        change.mutate(
          { method: "PUT", body: { key, made: one.asks_made && made ? made : null } },
          {
            onSuccess: () => {
              setKey("");
              onAdded();
            },
          },
        );
      }}
    >
      <details open={one.state === "missing"}>
        <summary>{said.how(one.cost.toLowerCase())}</summary>
        <ol>
          {one.steps.map((step) => (
            <li key={step}>{step}</li>
          ))}
        </ol>
        <p className="row">
          <a href={one.account_url} target="_blank" rel="noreferrer">
            {said.goTo(one.name)}
          </a>
          <a href={one.guide_url} target="_blank" rel="noreferrer">
            {said.guide}
          </a>
        </p>
      </details>
      <div className="row">
        <label>
          {said.key}{" "}
          <input
            type="password"
            autoComplete="off"
            required
            value={key}
            onChange={(event) => {
              setKey(event.target.value);
            }}
          />
        </label>
        {one.asks_made && (
          <label>
            {said.made}{" "}
            <input
              type="date"
              max={today()}
              value={made}
              onChange={(event) => {
                setMade(event.target.value);
              }}
            />
          </label>
        )}
        <button className="primary" disabled={change.isPending || key.trim() === ""}>
          {change.isPending ? said.testing : said.addTest}
        </button>
      </div>
      {one.wait && <small>{one.wait}</small>}
    </form>
  );
}

/** Today as a date field writes it, on the clock of the user. */
function today(): string {
  const now = new Date();
  const two = (part: number) => String(part).padStart(2, "0");
  return `${now.getFullYear()}-${two(now.getMonth() + 1)}-${two(now.getDate())}`;
}
