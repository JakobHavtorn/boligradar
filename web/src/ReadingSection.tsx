import { useReading, type Fact, type House, type ReadText } from "./api";
import { formatDate, sourceName } from "./format";
import { useModel } from "./model";
import { lowerFirst } from "./unknown";

const PLACES: Record<string, string> = {
  integrated: "inside the house",
  attached: "shares a wall with the house",
  freestanding: "stands alone",
};

/** What a model read in the text of the listing. Each fact shows the words that prove it. */
export function ReadingSection({ house }: { house: House }) {
  const { reading } = house;
  const { data: model } = useModel();
  const { mutate, isPending, error } = useReading(house.id);
  const isBusy = reading.state !== "idle";
  const isRead = reading.texts.some(({ read }) => read);
  const problem = error?.message ?? reading.problem;
  return (
    <section aria-labelledby="reading">
      <h2 id="reading">What the text says</h2>
      {reading.texts.length === 0 && <p>No listing of this home has a text that we have read.</p>}
      {reading.texts.map((text) => (
        <TextFacts key={text.listing_id} text={text} isOnly={reading.texts.length === 1} />
      ))}
      {isBusy && (
        <p className="row" role="status">
          {reading.state === "reading" ? "The model reads this home." : "This home waits for the model."}
          <button
            onClick={() => {
              mutate("stop");
            }}
          >
            Stop
          </button>
        </p>
      )}
      {!isBusy && reading.has_new_text && (
        <p className="row">
          <button
            disabled={isPending || !model?.is_on}
            onClick={() => {
              mutate("start");
            }}
          >
            {isRead ? "Read this home again" : "Read this home"}
          </button>
          {model && !model.is_on && <small>The model is off. Switch it on under Model, at the top.</small>}
        </p>
      )}
      {problem && <p role="alert">{problem}</p>}
      {isRead && (
        <small>A model read this, and it can be wrong. Boligradar checked that each quote is real.</small>
      )}
    </section>
  );
}

function TextFacts({ text, isOnly }: { text: ReadText; isOnly: boolean }) {
  const { read, facts, parking, not_stated: notStated, unverified, changes } = text;
  return (
    <>
      {!isOnly && <h3>{sourceName(text.source)}</h3>}
      {!read && !isOnly && <p>Not read yet.</p>}
      {read && facts.length + parking.length === 0 && (
        <p>The text states none of the facts that we look for.</p>
      )}
      {read && (facts.length > 0 || parking.length > 0) && (
        <table className="lines facts">
          <tbody>
            {facts.map((fact) => (
              <FactRow key={fact.key} fact={fact} />
            ))}
            {parking.map((one, index) =>
              one.facts.map((fact) => (
                <FactRow
                  key={`${index} ${fact.key}`}
                  fact={fact}
                  label={`${one.is_garage ? "Garage" : "Carport"}${fact.key === "kind" ? "" : `, ${lowerFirst(fact.label)}`}`}
                />
              )),
            )}
          </tbody>
        </table>
      )}
      {read && notStated.length > 0 && (
        <p>
          <span className="unknown">Not in the text:</span> {notStated.map(lowerFirst).join(", ")}.
        </p>
      )}
      {unverified.length > 0 && (
        <p>
          <span className="unknown">The model gave no real quote for:</span>{" "}
          {unverified.map(lowerFirst).join(", ")}.
        </p>
      )}
      {changes.map(({ since, removed, added }, index) => (
        <details key={index} open={index === 0}>
          <summary>The agent has changed the text since {formatDate(since)}</summary>
          <ul className="text-changes">
            {removed.map((one) => (
              <li key={`- ${one}`}>
                Removed: <del>{one}</del>
              </li>
            ))}
            {added.map((one) => (
              <li key={`+ ${one}`}>
                Added: <ins>{one}</ins>
              </li>
            ))}
          </ul>
        </details>
      ))}
      {read && (
        <p>
          <small>
            Read on {formatDate(read)} by {text.model}.{text.is_old && " The text has changed since."}
          </small>
        </p>
      )}
    </>
  );
}

function FactRow({ fact, label = fact.label }: { fact: Fact; label?: string }) {
  return (
    <tr>
      <th scope="row">
        {label}
        <q lang="da">{fact.quote}</q>
      </th>
      <td>
        {fact.key === "kind" ? "" : <span className="read">{inWords(fact)}</span>}
        {fact.confidence === "low" && <small>The model is not sure</small>}
      </td>
    </tr>
  );
}

function inWords({ key, value }: Fact): string {
  if (typeof value === "boolean") return value ? "Yes" : "No";
  return key === "placement" ? (PLACES[String(value)] ?? String(value)) : String(value);
}
