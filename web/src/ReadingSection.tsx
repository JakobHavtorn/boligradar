import { useCorrection, useReading, type Fact, type Field, type House } from "./api";
import { Evidence } from "./Evidence";
import { FactForm } from "./FactForm";
import { formatDate, formatNumber, formatValue } from "./format";
import { markedParts } from "./marks";
import { useModel } from "./model";
import { texts, write } from "./texts";
import { lowerFirst } from "./unknown";

interface Props {
  house: House;
  fields: Map<string, Field>;
}

/** What a model read in the texts, saw in the photos and weighed from the reports, with the evidence. */
export function ReadingSection({ house, fields, onLabel }: Props & { onLabel: () => void }) {
  const { reading } = house;
  const words = texts().home.reading;
  const { data: model } = useModel();
  const { mutate, isPending, error } = useReading(house.id);
  const isBusy = reading.state !== "idle";
  const isRead = reading.read !== null;
  const isDue = !isRead && (reading.texts.length > 0 || reading.photos_offered > 0);
  const news = reading.news.map((one) => words.news[one]);
  const problem = error?.message ?? (reading.problem && write(reading.problem));
  return (
    <section aria-labelledby="reading">
      <h3 id="reading">{words.title}</h3>
      {reading.texts.length === 0 && !isRead && <p>{words.noText}</p>}
      {(reading.texts.length > 0 || isRead || reading.corrections.length > 0) && (
        <details>
          <summary>{words.eachFact}</summary>
          {/* A link to the proof opens the details, because it points inside them. */}
          <div id="proof" className="stacked">
            {isRead && reading.photos_offered > 0 && (
              <p>
                <small>
                  {words.photosOf(reading.photos_shown, reading.photos_offered)}
                  {reading.photos_missed > 0 && words.photosMissed(reading.photos_missed)}
                </small>
              </p>
            )}
            {reading.facts.length > 0 && (
              <table className="lines facts">
                <tbody>
                  {reading.facts.map((fact) => (
                    <FactRow key={fact.key} fact={fact} house={house} field={fields.get(fact.key)} />
                  ))}
                </tbody>
              </table>
            )}
            {isRead && reading.facts.length === 0 && <p>{words.noneOfTheFacts}</p>}
            {isRead && reading.not_stated.length > 0 && (
              <p>
                <span className="unknown">{words.notStated}</span>{" "}
                {reading.not_stated.map((one) => lowerFirst(write(one))).join(", ")}.
              </p>
            )}
            {reading.unverified.length > 0 && (
              <p>
                <span className="unknown">{words.noRealEvidence}</span>{" "}
                {reading.unverified.map((one) => lowerFirst(write(one))).join(", ")}.
              </p>
            )}
            {reading.conflicts.map((one) => (
              <Conflict key={one.key} conflict={one} field={fields.get(one.key)} />
            ))}
            {reading.texts.map((text) => (
              <TextOfHome
                key={text.id}
                text={text}
                isOnly={reading.texts.length === 1}
                quotes={[
                  ...new Set(
                    reading.facts.flatMap((fact) =>
                      fact.evidence.flatMap((one) => (one.quote ? [one.quote] : [])),
                    ),
                  ),
                ]}
              />
            ))}
            <Corrections house={house} fields={fields} />
          </div>
        </details>
      )}
      {isBusy && (
        <p className="row" role="status">
          {reading.state === "reading" ? words.readsNow : words.waits}
          <button
            onClick={() => {
              mutate("stop");
            }}
          >
            {words.stop}
          </button>
        </p>
      )}
      {!isBusy && (isRead || news.length > 0 || isDue) && (
        <p className="row">
          <button
            disabled={isPending || !model?.is_on}
            onClick={() => {
              mutate("start");
            }}
          >
            {isRead ? words.readAgain : words.read}
          </button>
          {isRead && (
            <small>
              {news.length > 0 ? (
                <>
                  <b className="tag">{words.newTag}</b> {news.join(", and ")}.{words.readsAllAgain}
                </>
              ) : (
                words.nothingNew(formatDate(reading.read ?? ""))
              )}
            </small>
          )}
          {model && !model.is_on && <small>{texts().home.modelOff}</small>}
        </p>
      )}
      {problem && <p role="alert">{problem}</p>}
      {isRead && (
        <p>
          <small>
            {words.checked} {words.readBy(formatDate(reading.read ?? ""), reading.model ?? "")}
          </small>
        </p>
      )}
      {isRead && (
        <p>
          <button onClick={onLabel}>{words.label}</button>
        </p>
      )}
    </section>
  );
}

/** One fact of the reading: its value, and each piece of evidence that it rests on. */
function FactRow({ fact, house, field }: { fact: Fact; house: House; field: Field | undefined }) {
  const words = texts().home.reading;
  const attic = fact.key === "unused_attic" ? house.surroundings.buildings?.found?.used_attic : undefined;
  const isCorrected = house.reading.corrections.some(({ key }) => key === fact.key);
  const value = formatValue({ unit: field?.unit ?? "" }, fact.value);
  return (
    <tr>
      <th scope="row">
        {write(field?.label ?? fact.label)}
        <Evidence pieces={fact.evidence} />
        {attic !== undefined && (
          <small>{attic > 0 ? words.attic.yes(formatNumber(attic)) : words.attic.no}</small>
        )}
      </th>
      <td>
        {isCorrected ? <del>{value}</del> : <span className="read">{value}</span>}
        {fact.confidence === "low" && <small>{words.notSure}</small>}
        {field && <FactForm home={house.id} field={field} value={fact.value} />}
      </td>
    </tr>
  );
}

/** A fact whose sources disagree: each answer with its own evidence. Code does not choose a side. */
function Conflict({
  conflict,
  field,
}: {
  conflict: House["reading"]["conflicts"][number];
  field: Field | undefined;
}) {
  return (
    <p className="other-value">
      <span className="unknown">
        {write(field?.label ?? conflict.label)}: {texts().home.theHome.conflict}
      </span>{" "}
      {conflict.sides.map((side, at) => (
        <span key={at}>
          {at > 0 && " / "}
          <b>{side.value}</b>
          <Evidence pieces={side.evidence} />
        </span>
      ))}
    </p>
  );
}

/** One text of the home, with what the agent changed in it and the whole text with quotes marked. */
function TextOfHome({
  text,
  isOnly,
  quotes,
}: {
  text: House["reading"]["texts"][number];
  isOnly: boolean;
  quotes: string[];
}) {
  const words = texts().home.reading;
  return (
    <>
      {!isOnly && <h4>{text.source}</h4>}
      {text.changes.map(({ since, removed, added }, index) => (
        <details key={index} open={index === 0}>
          <summary>{words.changedText(formatDate(since))}</summary>
          <ul className="text-changes">
            {removed.map((one) => (
              <li key={`- ${one}`}>
                {words.removed} <del>{one}</del>
              </li>
            ))}
            {added.map((one) => (
              <li key={`+ ${one}`}>
                {words.added} <ins>{one}</ins>
              </li>
            ))}
          </ul>
        </details>
      ))}
      <details>
        <summary>{words.wholeText}</summary>
        <p className="note-text" lang="da">
          {markedParts(text.text, quotes).map((part, index) =>
            part.isQuote ? <mark key={index}>{part.text}</mark> : <span key={index}>{part.text}</span>,
          )}
        </p>
      </details>
    </>
  );
}

/** What the user says about the facts. It counts, also when the model reads the home again. */
function Corrections({ house, fields }: Props) {
  const { mutate } = useCorrection(house.id);
  const words = texts().home.reading;
  const { corrections } = house.reading;
  if (corrections.length === 0) return null;
  return (
    <>
      <h4>{words.whatYouSay}</h4>
      <table className="lines facts">
        <tbody>
          {corrections.map(({ key, label, value }) => (
            <tr key={key}>
              <th scope="row">{write(label)}</th>
              <td>
                {value === null ? (
                  <span className="unknown">{words.notWhatModelRead}</span>
                ) : (
                  formatValue({ unit: fields.get(key)?.unit ?? "" }, value)
                )}
                <button
                  aria-label={words.takeBackAria(write(label))}
                  onClick={() => {
                    mutate({ fact: key, value: undefined });
                  }}
                >
                  {words.takeBack}
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}
