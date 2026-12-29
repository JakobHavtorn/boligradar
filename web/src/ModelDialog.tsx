import { useState } from "react";

import { Dialog } from "./Dialog";
import { useAccounts, useModel, useModelSwitch, type ModelState, type Offer } from "./model";

const PROGRAMS: Record<string, string> = { "claude-code": "Claude Code", opencode: "opencode" };

/** Says which account gets which data, and switches the model on and off. */
export function ModelDialog({ onClose }: { onClose: () => void }) {
  const { data: model, error } = useModel();
  return (
    <Dialog onClose={onClose} aria-labelledby="model-title" className="model">
      <h2 id="model-title">Model</h2>
      <p>
        A language model can read what no field and no register says. It is off until you switch it on. All
        else works without it.
      </p>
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
  return (
    <>
      {model.problem && <p role="alert">{model.problem}</p>}
      {isPending && <p role="status">Looking for accounts on this computer…</p>}
      {error && <p role="alert">{error.message}</p>}
      {(offers.length > 1 || (!account && offers.length > 0)) && (
        <fieldset>
          <legend>Account</legend>
          {offers.map((one) => (
            <label key={one.sign_in}>
              <input
                type="radio"
                name="account"
                checked={one.sign_in === offer?.sign_in}
                onChange={() => {
                  setPicked(one);
                }}
              />
              {one.account.name} <small>{through(one)}</small>
            </label>
          ))}
        </fieldset>
      )}
      {offer && (
        <>
          <dl>
            <div>
              <dt>Goes to</dt>
              <dd>{offer.account.provider}</dd>
            </div>
            <div>
              <dt>Account</dt>
              <dd>{offer.account.name}</dd>
            </div>
            <div>
              <dt>Through</dt>
              <dd>{PROGRAMS[offer.harness] ?? offer.harness}</dd>
            </div>
          </dl>
          <div className="row">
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
          </div>
          <h3>What goes there</h3>
          <ul>
            <li>When a home is read: the text of its listings, and what is known about the home.</li>
            <li>For what no text states: some photos of the listing, without the address of the home.</li>
            <li>
              By itself: the homes of your searches, the best scores first, up to a limit each day. A search
              can leave its homes out.
            </li>
            <li>
              By itself: the text of each document of a home, which you added or Boligradar fetched. A report
              can name people. Pictures of its pages go only when you allow them.
            </li>
            <li>When you ask a question: the question, and what the model looks up to answer it.</li>
          </ul>
          <p>
            <small>
              With an account of an employer, the employer may see it. Sign in to another account with its own
              program, and open this window again.
            </small>
          </p>
          <div className="row">
            {!(model.is_on && isPresent) && (
              <button
                className="primary"
                disabled={change.isPending || !offer.reading || !offer.assistant}
                onClick={() => {
                  const { account: allowed, sign_in, reading, assistant } = offer;
                  change.mutate({ ...allowed, sign_in, reading, assistant });
                }}
              >
                {model.is_on
                  ? "Allow this account, and use it"
                  : "Allow this account, and switch the model on"}
              </button>
            )}
            {model.is_on && (
              <button
                disabled={change.isPending}
                onClick={() => {
                  change.mutate(null);
                }}
              >
                Switch the model off
              </button>
            )}
            {model.is_on && <span role="status">The model is on, with {account?.name}.</span>}
          </div>
        </>
      )}
      {change.error && <p role="alert">{change.error.message}</p>}
      {model.calls_today > 0 && (
        <p>
          Today: {model.calls_today} {model.calls_today === 1 ? "call" : "calls"}, for{" "}
          {model.cost_today.toLocaleString("da-DK", { maximumFractionDigits: 3 })} dollars at list price. A
          subscription has no price for each call. They count towards its limit.
        </p>
      )}
    </>
  );
}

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
      {label}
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
