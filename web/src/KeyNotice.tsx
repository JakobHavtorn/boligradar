import { formatDate } from "./format";
import { texts } from "./texts";
import { troubleOf, useKeyChange, useKeys, type Key } from "./keys";

/** Says that a key has stopped working, ends soon or is not there, and leads to the keys. */
export function KeyNotice({ onOpen }: { onOpen: () => void }) {
  const { data: keys } = useKeys();
  const troubled = keys?.filter((key) => troubleOf(key) !== null) ?? [];
  if (troubled.length === 0) return null;
  const said = texts().windows.keys;
  return (
    <section className="alert key-notice" aria-label={said.title}>
      {troubled.map((key) => (
        <Trouble key={key.id} one={key} />
      ))}
      <p className="row">
        <button onClick={onOpen}>{texts().windows.keys.openKeys}</button>
        {troubled
          .filter((key) => key.state === "missing")
          .map((key) => (
            <Hide key={key.id} one={key} />
          ))}
      </p>
    </section>
  );
}

function Trouble({ one }: { one: Key }) {
  const trouble = troubleOf(one);
  const said = texts().windows.keys.notice;
  if (trouble === "refused") {
    return (
      <p role="alert">
        <b>{said.refused(one.name)}</b> {said.mayHaveEnded} {lower(one.without)}
      </p>
    );
  }
  if (trouble === "ending" && one.ends) {
    return (
      <p role="alert">
        <b>{said.ends(one.name, formatDate(one.ends))}</b> {said.renew}
      </p>
    );
  }
  return (
    <p>
      <b>{said.missing(one.name)}</b> {said.withoutOne} {lower(one.without)} {said.rest}
    </p>
  );
}

function Hide({ one }: { one: Key }) {
  const change = useKeyChange(one.id);
  return (
    <button
      disabled={change.isPending}
      onClick={() => {
        change.mutate({ path: "/hide", method: "POST" });
      }}
    >
      {texts().windows.keys.notice.hide(one.name)}
    </button>
  );
}

const lower = (text: string) => text.charAt(0).toLowerCase() + text.slice(1);
