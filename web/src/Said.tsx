import type { Sentence } from "./server";
import { write } from "./texts";

/** A sentence of the server, in the language of the page.
 *
 * A sentence that only exists in English, such as an error that we did not plan or a warning that was
 * stored before the keys, says so with `lang`, so that a screen reader reads it as English.
 */
export function Said({ sentence }: { sentence: Sentence }) {
  return <span lang={sentence.key === "raw" ? "en" : undefined}>{write(sentence)}</span>;
}

/** The sentences of one run, in the languages that they were written in, with a space between them. */
export function Sentences({ list }: { list: Sentence[] }) {
  return (
    <>
      {list.map((one, at) => (
        <span key={at}>
          {at > 0 && " "}
          <Said sentence={one} />
        </span>
      ))}
    </>
  );
}
