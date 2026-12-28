import { useEffect, useRef } from "react";

import { useModel, useModelSwitch, type ModelState } from "./model";

const PROGRAMS: Record<string, string> = { "claude-code": "Claude Code", opencode: "opencode" };

/** Says which account gets which data, and switches the model on and off. */
export function ModelDialog({ onClose }: { onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const { data: model, error } = useModel();
  useEffect(() => {
    dialog.current?.showModal();
  }, []);
  return (
    <dialog ref={dialog} onClose={onClose} aria-labelledby="model-title" className="model">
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
    </dialog>
  );
}

function Switch({ model }: { model: ModelState }) {
  const change = useModelSwitch();
  const { account } = model;
  return (
    <>
      {model.problem && <p role="alert">{model.problem}</p>}
      {account && (
        <>
          <dl>
            <div>
              <dt>Goes to</dt>
              <dd>{account.provider}</dd>
            </div>
            <div>
              <dt>Account</dt>
              <dd>{account.name}</dd>
            </div>
            <div>
              <dt>Through</dt>
              <dd>{PROGRAMS[model.harness] ?? model.harness}</dd>
            </div>
            <div>
              <dt>Models</dt>
              <dd>
                {model.reading} reads homes, and {model.assistant} answers questions
              </dd>
            </div>
          </dl>
          <h3>What goes there</h3>
          <ul>
            <li>When a home is read: the text of its listings, and what is known about the home.</li>
            <li>For what no text states: some photos of the listing, without the address of the home.</li>
            <li>When you let it read a document: its text, and pictures of its pages if you allow them.</li>
            <li>When you ask a question: the question, and what the model looks up to answer it.</li>
          </ul>
          <p>
            <small>
              With an account of an employer, the employer may see it. The file settings.toml names the
              program, the models and the folder with the sign-in.
            </small>
          </p>
          <div className="row">
            <button
              className={model.is_on ? "" : "primary"}
              disabled={change.isPending}
              onClick={() => {
                change.mutate(model.is_on ? null : account);
              }}
            >
              {model.is_on ? "Switch the model off" : "Allow this account, and switch the model on"}
            </button>
            {model.is_on && <span role="status">The model is on.</span>}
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
