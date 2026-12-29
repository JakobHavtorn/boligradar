import { formatDate } from "./format";
import { troubleOf, useKeyChange, useKeys, type Key } from "./keys";

/** Says that a key has stopped working, ends soon or is not there, and leads to the keys. */
export function KeyNotice({ onOpen }: { onOpen: () => void }) {
  const { data: keys } = useKeys();
  const troubled = keys?.filter((key) => troubleOf(key) !== null) ?? [];
  if (troubled.length === 0) return null;
  return (
    <section className="alert key-notice" aria-label="Keys">
      {troubled.map((key) => (
        <Trouble key={key.id} one={key} />
      ))}
      <p className="row">
        <button onClick={onOpen}>Open Keys</button>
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
  if (trouble === "refused") {
    return (
      <p role="alert">
        <b>{one.name} does not accept your key.</b> It may have ended. Until it works: {lower(one.without)}
      </p>
    );
  }
  if (trouble === "ending" && one.ends) {
    return (
      <p role="alert">
        <b>
          Your key for {one.name} ends on {formatDate(one.ends)}.
        </b>{" "}
        Renew it or make a new one before that.
      </p>
    );
  }
  return (
    <p>
      <b>There is no key for {one.name}.</b> Without one: {lower(one.without)} The rest works.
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
      Do not ask for {one.name} again
    </button>
  );
}

const lower = (text: string) => text.charAt(0).toLowerCase() + text.slice(1);
