import { useId, useState } from "react";

import { Dialog } from "./Dialog";
import { useAccounts, useDayOfReading, useModel, useModelSwitch, type ModelState, type Offer } from "./model";
import { ReadMore } from "./ReadMore";

const PROGRAMS: Record<string, string> = { "claude-code": "Claude Code", opencode: "opencode" };

/** Says which account gets which data, and switches the model on and off. */
export function ModelDialog({ onClose }: { onClose: () => void }) {
  const { data: model, error } = useModel();
  return (
    <Dialog onClose={onClose} aria-labelledby="model-title" className="model">
      <h2 id="model-title">Model</h2>
      {error && <p role="alert">{error.message}</p>}
      {model && <Switch model={model} />}
      <form method="dialog">
        <button>Close</button>
      </form>
    </Dialog>
  );
}

function Switch({ model }: { model: ModelState }) {
  const change = useModelSwitch();
  const { data: found, error, isPending } = useAccounts();
  const [picked, setPicked] = useState<Offer>();
  const { sign_in, harness, account, reading, assistant } = model;
  const present = account && { sign_in, harness, account, reading, assistant, models: [] };
  const offers = found ?? (present ? [present] : []);
  const offer = picked ?? offers.find((one) => one.sign_in === sign_in);
  const isPresent = offer?.sign_in === sign_in && offer.reading === reading && offer.assistant === assistant;
  const isInUse = model.is_on && isPresent;
  return (
    <>
      <div className="model-state">
        {model.is_on ? (
          <>
            <p role="status">The model is on, with {account?.name}.</p>
            <button
              disabled={change.isPending}
              onClick={() => {
                change.mutate(null);
              }}
            >
              Switch the model off
            </button>
          </>
        ) : (
          <p>The model is off. It can read what no field and no register says. All else works without it.</p>
        )}
      </div>
      {model.problem && <p role="alert">{model.problem}</p>}
      {model.is_on && <Today model={model} />}
      {isPending && <p role="status">Looking for accounts on this computer…</p>}
      {error && <p role="alert">{error.message}</p>}
      {offers.length > 0 && (
        <fieldset>
          <legend>Account</legend>
          {offers.map((one) => (
            <label key={one.sign_in} className="model-account">
              <input
                type="radio"
                name="account"
                checked={one.sign_in === offer?.sign_in}
                onChange={() => {
                  setPicked(one);
                }}
              />
              <span>
                {one.account.name}
                <small>
                  To {one.account.provider}, through {through(one)}
                </small>
              </span>
            </label>
          ))}
          <small>To use another account, sign in with its own program and open this window again.</small>
        </fieldset>
      )}
      {offer && (
        <>
          <section className="model-choices" aria-label="Models">
            <ModelChoice
              label="Reads homes"
              models={offer.models}
              value={offer.reading}
              onChange={(name) => {
                setPicked({ ...offer, reading: name });
              }}
            />
            <ModelChoice
              label="Answers questions"
              models={offer.models}
              value={offer.assistant}
              onChange={(name) => {
                setPicked({ ...offer, assistant: name });
              }}
            />
          </section>
          {/* Nobody allows an account before this has been on the screen. */}
          <details open={!isInUse} key={String(isInUse)}>
            <summary>What the model gets to see</summary>
            <WhatGoesThere />
          </details>
          {!isInUse && (
            <button
              className="primary"
              disabled={change.isPending || !offer.reading || !offer.assistant}
              onClick={() => {
                const { account: allowed, sign_in, reading, assistant } = offer;
                change.mutate({ ...allowed, sign_in, reading, assistant });
              }}
            >
              {model.is_on ? "Allow this account, and use it" : "Allow this account, and switch the model on"}
            </button>
          )}
        </>
      )}
      {change.error && <p role="alert">{change.error.message}</p>}
    </>
  );
}

/** What the model did today, and the way to let it read more. */
function Today({ model: { is_on: isOn, calls_today: calls, cost_today: cost } }: { model: ModelState }) {
  const { data: day } = useDayOfReading(isOn);
  const title = useId();
  const dollars = cost.toLocaleString("da-DK", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  return (
    <section aria-labelledby={title}>
      <h3 id={title}>Today</h3>
      {day && (
        <div className="model-state">
          <p>
            {day.read_today} of {day.limit} homes read
            {day.waiting > 0 && `, ${day.waiting} ${day.waiting === 1 ? "waits" : "wait"}`}
          </p>
          <ReadMore day={day} />
        </div>
      )}
      {calls > 0 && (
        <small>
          {calls} {calls === 1 ? "call" : "calls"}, worth {dollars} dollars at list price. With a subscription
          they count towards its limit instead.
        </small>
      )}
    </section>
  );
}

const WhatGoesThere = () => (
  <dl>
    <div>
      <dt>Homes</dt>
      <dd>
        The listing texts and the known facts. Some photos too, without the address. It reads the best scores
        first, by itself.
      </dd>
    </div>
    <div>
      <dt>Documents</dt>
      <dd>
        The text of each one, by itself. A report can name people. Pictures go only when you allow them.
      </dd>
    </div>
    <div>
      <dt>Questions</dt>
      <dd>Your question, and what the model looks up to answer it.</dd>
    </div>
    <div>
      <dt>Who sees it</dt>
      <dd>The company behind the model. With an account from work, your employer may see it too.</dd>
    </div>
  </dl>
);

/** The sign-in of an account, such as "Claude Code, ~/.claude-own". */
function through({ harness, sign_in }: Offer) {
  const place = sign_in.slice(sign_in.indexOf(":") + 1).replace(/^(\/Users|\/home)\/[^/]+/, "~");
  return [PROGRAMS[harness] ?? harness, sign_in.includes(":") && place].filter(Boolean).join(", ");
}

function ModelChoice(props: {
  label: string;
  models: string[];
  value: string;
  onChange: (name: string) => void;
}) {
  const { label, models, value, onChange } = props;
  return (
    <label>
      <span>{label}</span>
      <select
        value={value}
        onChange={(event) => {
          onChange(event.target.value);
        }}
      >
        {!value && <option value="">Choose a model</option>}
        {(models.length ? models : [value]).map((name) => (
          <option key={name}>{name}</option>
        ))}
      </select>
    </label>
  );
}
