import { useId, useState } from "react";
import { write } from "./texts";

import { Sheet } from "./Dialog";
import { NumberField } from "./editor/NumberField";
import {
  useAccounts,
  useAtOnce,
  useDayOfReading,
  useModel,
  useModelSwitch,
  usePerDay,
  useSetPerDay,
  type DayOfReading,
  type ModelState,
  type Offer,
} from "./model";
import { ReadMore } from "./ReadMore";
import { texts } from "./texts";

const PROGRAMS: Record<string, string> = { "claude-code": "Claude Code", opencode: "opencode" };

/** Says which account gets which data, and switches the model on and off. */
export function ModelDialog({ onClose }: { onClose: () => void }) {
  const { data: model, error } = useModel();
  const said = texts().windows.model;
  return (
    <Sheet title={said.title} className="model" onClose={onClose}>
      {error && <p role="alert">{error.message}</p>}
      {model && <Switch model={model} />}
    </Sheet>
  );
}

function Switch({ model }: { model: ModelState }) {
  const change = useModelSwitch();
  const { data: found, error, isPending } = useAccounts();
  const [picked, setPicked] = useState<Offer>();
  const models = useId();
  const { sign_in, harness, account, reading, assistant } = model;
  const present = account && { sign_in, harness, account, reading, assistant, models: [] };
  const offers = found ?? (present ? [present] : []);
  const offer = picked ?? offers.find((one) => one.sign_in === sign_in);
  const isPresent = offer?.sign_in === sign_in && offer.reading === reading && offer.assistant === assistant;
  const isInUse = model.is_on && isPresent;
  const said = texts().windows.model;
  return (
    <>
      <div className="model-state">
        {model.is_on ? (
          <>
            <p role="status">{said.on(account?.name ?? "")}</p>
            <button
              disabled={change.isPending}
              onClick={() => {
                change.mutate(null);
              }}
            >
              {said.switchOff}
            </button>
          </>
        ) : (
          <p>{said.off}</p>
        )}
      </div>
      {model.problem && <p role="alert">{write(model.problem)}</p>}
      <EachDay />
      {model.is_on && <Today model={model} />}
      {isPending && <p role="status">{said.looking}</p>}
      {error && <p role="alert">{error.message}</p>}
      {offers.length > 0 && (
        <fieldset>
          <legend>{said.account}</legend>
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
                <small>{said.to(one.account.provider, through(one))}</small>
              </span>
            </label>
          ))}
          <small>{said.another}</small>
        </fieldset>
      )}
      {offer && (
        <>
          <section className="model-choices" aria-labelledby={models}>
            <h3 id={models}>{said.models}</h3>
            <ModelChoice
              label={said.reads}
              models={offer.models}
              value={offer.reading}
              onChange={(name) => {
                setPicked({ ...offer, reading: name });
              }}
            />
            <ModelChoice
              label={said.answers}
              models={offer.models}
              value={offer.assistant}
              onChange={(name) => {
                setPicked({ ...offer, assistant: name });
              }}
            />
          </section>
          {/* Nobody allows an account before this has been on the screen. */}
          <details open={!isInUse} key={String(isInUse)}>
            <summary>{said.what}</summary>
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
              {model.is_on ? said.allowUse : said.allowOn}
            </button>
          )}
        </>
      )}
      {change.error && <p role="alert">{change.error.message}</p>}
    </>
  );
}

/** How many homes the model may read by itself each day. The page shows a new number at once. */
function EachDay() {
  const { data } = usePerDay();
  const change = useSetPerDay();
  const title = useId();
  const said = texts().windows.model;
  return (
    <section aria-labelledby={title}>
      <h3 id={title}>{said.eachDay}</h3>
      <div className="row">
        <span>{said.homesADay}</span>
        <NumberField
          label={said.homesADay}
          value={data?.per_day ?? null}
          unit=""
          step={1}
          most={2_000}
          onChange={(value) => {
            if (value !== null) change.mutate(value);
          }}
        />
      </div>
      <small>{said.homesADayNote}</small>
      {change.error && <p role="alert">{change.error.message}</p>}
    </section>
  );
}

/** What the model did today, and the way to let it read more. */
function Today({ model: { is_on: isOn, calls_today: calls, cost_today: cost } }: { model: ModelState }) {
  const { data: day } = useDayOfReading(isOn);
  const title = useId();
  const dollars = cost.toLocaleString("da-DK", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const said = texts().windows.model;
  return (
    <section aria-labelledby={title}>
      <h3 id={title}>{said.today}</h3>
      {day && (
        <div className="model-state">
          <p>
            {said.read(day.read_today, day.limit)}
            {day.waiting > 0 && said.waits(day.waiting)}
          </p>
          <ReadMore day={day} />
        </div>
      )}
      {day && <AtOnce day={day} />}
      {calls > 0 && <small>{said.calls(calls, dollars)}</small>}
    </section>
  );
}

/** How many homes the model reads at the same time, beside each other. */
function AtOnce({ day }: { day: DayOfReading }) {
  const said = texts().windows.model;
  const { mutate, isPending, error } = useAtOnce();
  return (
    <section className="model-choices" aria-label={said.atOnce}>
      <label>
        <span>{said.atOnce}</span>
        <input
          type="number"
          min={1}
          max={10}
          key={day.at_once}
          defaultValue={day.at_once}
          disabled={isPending}
          onBlur={(event) => {
            const homes = Number(event.currentTarget.value);
            if (Number.isInteger(homes) && homes !== day.at_once && 1 <= homes && homes <= 10) {
              mutate(homes);
            }
          }}
        />
      </label>
      <small>{said.atOnceText}</small>
      {error && (
        <p role="alert" className="reason">
          {error.message}
        </p>
      )}
    </section>
  );
}

const WhatGoesThere = () => {
  const said = texts().windows.model.whatGoes;
  return (
    <dl>
      <div>
        <dt>{said.homes}</dt>
        <dd>{said.homesText}</dd>
      </div>
      <div>
        <dt>{said.documents}</dt>
        <dd>{said.documentsText}</dd>
      </div>
      <div>
        <dt>{said.questions}</dt>
        <dd>{said.questionsText}</dd>
      </div>
      <div>
        <dt>{said.who}</dt>
        <dd>{said.whoText}</dd>
      </div>
    </dl>
  );
};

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
        {!value && <option value="">{texts().windows.model.choose}</option>}
        {(models.length ? models : [value]).map((name) => (
          <option key={name}>{name}</option>
        ))}
      </select>
    </label>
  );
}
