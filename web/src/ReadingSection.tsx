import { useCorrection, useReading, type Fact, type Field, type House, type ReadText } from "./api";
import { FactForm } from "./FactForm";
import { formatDate, formatNumber, formatValue, sourceName } from "./format";
import { markedParts } from "./marks";
import { useModel } from "./model";
import { SeenFacts } from "./SeenFacts";
import { lowerFirst, upperFirst } from "./unknown";

interface Props {
  house: House;
  fields: Map<string, Field>;
}

/** What a model read in the text and saw in the photos. Each fact shows the words or the photo behind it. */
export function ReadingSection({ house, fields, onLabel }: Props & { onLabel: () => void }) {
  const { reading } = house;
  const { data: model } = useModel();
  const { mutate, isPending, error } = useReading(house.id);
  const isBusy = reading.state !== "idle";
  const isRead = reading.texts.some(({ read }) => read) || reading.photos.looked !== null;
  const news = newsOf(reading);
  const problem = error?.message ?? reading.problem;
  return (
    <section aria-labelledby="reading">
      <h3 id="reading">What the text and the photos say</h3>
      {reading.texts.length === 0 && <p>No listing of this home has a text that we have read.</p>}
      {(reading.texts.length > 0 || reading.photos.looked !== null || reading.corrections.length > 0) && (
        <details>
          <summary>Each fact with the words or the photo behind it</summary>
          {/* A link to the proof opens the details, because it points inside them. */}
          <div id="proof" className="stacked">
            {reading.texts.map((text) => (
              <TextFacts
                key={text.listing_id}
                house={house}
                fields={fields}
                text={text}
                isOnly={reading.texts.length === 1}
              />
            ))}
            <SeenFacts house={house} fields={fields} />
            <Corrections house={house} fields={fields} />
          </div>
        </details>
      )}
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
      {!isBusy && (isRead || news.length > 0) && (
        <p className="row">
          <button
            disabled={isPending || !model?.is_on}
            onClick={() => {
              mutate("start");
            }}
          >
            {isRead ? "Read this home again" : "Read this home"}
          </button>
          {isRead && (
            <small>
              {news.length > 0 ? (
                <>
                  <b className="tag">New</b> {upperFirst(news.join(", and "))}. The model reads only what is
                  new.
                </>
              ) : (
                `Nothing is new since ${formatDate(lastRead(reading))}. The model then reads all of it again, and its answers can differ.`
              )}
            </small>
          )}
          {model && !model.is_on && <small>The model is off. Switch it on under Model, at the top.</small>}
        </p>
      )}
      {problem && <p role="alert">{problem}</p>}
      {isRead && (
        <small>
          A model read this, and it can be wrong. Boligradar checked that each quote is real. Nothing checks
          what a model sees in a photo, so look at the photo too.
        </small>
      )}
      {isRead && (
        <p>
          <button onClick={onLabel}>Label this home</button>
        </p>
      )}
    </section>
  );
}

/** What the model has not read or seen yet, in words. */
function newsOf({ texts, has_new_text: hasNewText, photos }: House["reading"]): string[] {
  const isTextNew = texts.some(({ read, is_old: isOld }) => !read || isOld);
  return [
    ...(hasNewText
      ? [isTextNew ? "a text is new or has changed" : "Boligradar looks for more in the texts now"]
      : []),
    ...(photos.has_new ? ["there is more to see in the photos"] : []),
  ];
}

/** When the model last read a text or looked at the photos. */
const lastRead = ({ texts, photos }: House["reading"]): string =>
  [...texts.map(({ read }) => read), photos.looked].reduce<string>(
    (last, one) => (one && one > last ? one : last),
    "",
  );

function TextFacts({ house, fields, text, isOnly }: Props & { text: ReadText; isOnly: boolean }) {
  const { read, facts, not_stated: notStated, unverified, changes } = text;
  return (
    <>
      {!isOnly && <h4>{sourceName(text.source)}</h4>}
      {!read && !isOnly && <p>Not read yet.</p>}
      {read && facts.length === 0 && <p>The text states none of the facts that we look for.</p>}
      {facts.length > 0 && (
        <table className="lines facts">
          <tbody>
            {facts.map((fact) => (
              <FactRow key={fact.key} fact={fact} house={house} field={fields.get(fact.key)} />
            ))}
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
      <details>
        <summary>The whole text</summary>
        <p className="note-text" lang="da">
          {markedParts(
            text.text,
            facts.map(({ quote }) => quote),
          ).map((part, index) =>
            part.isQuote ? <mark key={index}>{part.text}</mark> : <span key={index}>{part.text}</span>,
          )}
        </p>
      </details>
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

function FactRow({ fact, house, field }: { fact: Fact; house: House; field: Field | undefined }) {
  const attic = fact.key === "unused_attic" ? house.surroundings.buildings?.found?.used_attic : undefined;
  const isCorrected = house.reading.corrections.some(({ key }) => key === fact.key);
  const value = formatValue({ unit: field?.unit ?? "" }, fact.value);
  return (
    <tr>
      <th scope="row">
        {fact.label}
        <q lang="da">{fact.quote}</q>
        {attic !== undefined && (
          <small>
            {attic > 0
              ? `The building register has ${formatNumber(attic)} m² of attic in use`
              : "The building register has no attic in use"}
          </small>
        )}
      </th>
      <td>
        {isCorrected ? <del>{value}</del> : <span className="read">{value}</span>}
        {fact.confidence === "low" && <small>The model is not sure</small>}
        {field && <FactForm home={house.id} field={field} value={fact.value} />}
      </td>
    </tr>
  );
}

/** What the user says about the facts. It counts, also when the model reads the text again. */
function Corrections({ house, fields }: Props) {
  const { mutate } = useCorrection(house.id);
  const { corrections } = house.reading;
  if (corrections.length === 0) return null;
  return (
    <>
      <h4>What you say</h4>
      <table className="lines facts">
        <tbody>
          {corrections.map(({ key, label, value }) => (
            <tr key={key}>
              <th scope="row">{label}</th>
              <td>
                {value === null ? (
                  <span className="unknown">not what the model read</span>
                ) : (
                  formatValue({ unit: fields.get(key)?.unit ?? "" }, value)
                )}
                <button
                  aria-label={`Take back what you say about ${label}`}
                  onClick={() => {
                    mutate({ fact: key, value: undefined });
                  }}
                >
                  Take back
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}
