import { useEffect, useRef, useState } from "react";

import { formatDate, formatMoment } from "./format";
import { useKeyChange, useKeys, type Key, type KeyState } from "./keys";

const STATES: Record<KeyState, string> = {
  works: "Works",
  missing: "Not set up",
  refused: "Not accepted",
  unknown: "Could not be checked",
};
const RESULTS: Record<KeyState, string> = { ...STATES, unknown: "The service does not answer now" };

/** Shows each key that Boligradar can use, and adds, tests and removes them. */
export function KeysDialog({ onClose }: { onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const { data: keys, error } = useKeys();
  useEffect(() => {
    dialog.current?.showModal();
  }, []);
  return (
    <dialog ref={dialog} onClose={onClose} aria-labelledby="keys-title" className="keys">
      <h2 id="keys-title">Keys</h2>
      <p>
        Some services give their data only to people with a key. Boligradar works without them, but shows
        less. A key stays in a file on this computer, and goes only to its own service.
      </p>
      {error && <p role="alert">{error.message}</p>}
      {keys?.map((key) => (
        <OneKey key={key.id} one={key} />
      ))}
      <form method="dialog">
        <button>Close</button>
      </form>
    </dialog>
  );
}

function OneKey({ one }: { one: Key }) {
  const change = useKeyChange(one.id);
  const [isReplacing, setIsReplacing] = useState(false);
  const has = one.state !== "missing";
  const isTested = change.isSuccess && !change.isPending && change.variables.path === "/test";
  return (
    <section aria-label={one.name}>
      <h3>
        {one.name} <span className={`key-state ${one.state}`}>{stateOf(one)}</span>
      </h3>
      <p>
        <b>Without it:</b> {one.without}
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
            Test
          </button>
          {isTested && (
            <span role="status">
              {one.new ? `The new key: ${RESULTS[one.new.state]}` : RESULTS[one.state]}
            </span>
          )}
          {!isReplacing && (
            <button
              onClick={() => {
                setIsReplacing(true);
              }}
            >
              Replace
            </button>
          )}
          <button
            disabled={change.isPending}
            onClick={() => {
              if (!window.confirm(`Remove the key for ${one.name} from this computer?`)) return;
              change.mutate({ method: "DELETE" });
            }}
          >
            Remove
          </button>
          <a href={one.account_url} target="_blank" rel="noreferrer">
            Your account at {one.name}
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

const stateOf = (one: Key) => (one.state === "works" && one.is_ending ? "Ends soon" : STATES[one.state]);

function Facts({ one }: { one: Key }) {
  const change = useKeyChange(one.id);
  const [made, setMade] = useState("");
  return (
    <dl>
      <div>
        <dt>Key</dt>
        <dd>{one.tail ? `ends with ${one.tail}` : "too short to show a part of it"}</dd>
      </div>
      <div>
        <dt>Added</dt>
        <dd>{one.added ? formatMoment(one.added) : "not known"}</dd>
      </div>
      <div>
        <dt>Last worked</dt>
        <dd>{one.worked ? formatMoment(one.worked) : "not known"}</dd>
      </div>
      <div>
        <dt>Ends</dt>
        <dd>
          {one.ends ? formatDate(one.ends) : "not known"}
          {one.asks_made && !one.made && (
            <form
              className="row"
              onSubmit={(event) => {
                event.preventDefault();
                change.mutate({ path: "/made", method: "PUT", body: { made } });
              }}
            >
              <label>
                When was it made?{" "}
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
              <button disabled={change.isPending || !made}>Save</button>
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
  return (
    <div className="new-key">
      <p>
        <b>A new key waits{one.new.tail && `, which ends with ${one.new.tail}`}.</b> It replaces the old one
        as soon as it works.{" "}
        {one.new.state === "unknown" ? "It could not be checked yet." : "Not accepted yet."} {one.wait}
      </p>
      <div className="row">
        <button
          disabled={change.isPending}
          onClick={() => {
            change.mutate({ path: "/new", method: "POST" });
          }}
        >
          Use it anyway
        </button>
        <button
          disabled={change.isPending}
          onClick={() => {
            change.mutate({ path: "/new", method: "DELETE" });
          }}
        >
          Keep the old one
        </button>
      </div>
    </div>
  );
}

function AddKey({ one, change, onAdded }: { one: Key; change: Change; onAdded: () => void }) {
  const [key, setKey] = useState("");
  const [made, setMade] = useState(today());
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
        <summary>How to get one ({one.cost.toLowerCase()})</summary>
        <ol>
          {one.steps.map((step) => (
            <li key={step}>{step}</li>
          ))}
        </ol>
        <p className="row">
          <a href={one.account_url} target="_blank" rel="noreferrer">
            Go to {one.name}
          </a>
          <a href={one.guide_url} target="_blank" rel="noreferrer">
            Its guide
          </a>
        </p>
      </details>
      <div className="row">
        <label>
          Key{" "}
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
            Made on{" "}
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
          {change.isPending ? "Testing" : "Add and test"}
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
