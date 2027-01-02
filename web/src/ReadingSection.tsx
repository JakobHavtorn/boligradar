import { useCorrection, useReading, type Fact, type Field, type House, type ReadText } from "./api";
import { FactForm } from "./FactForm";
import { formatDate, formatNumber, formatValue, sourceName } from "./format";
import { markedParts } from "./marks";
import { useModel } from "./model";
import { SeenFacts } from "./SeenFacts";
import { texts, write } from "./texts";
import { lowerFirst, upperFirst } from "./unknown";

interface Props {
  house: House;
  fields: Map<string, Field>;
}

/** What a model read in the text and saw in the photos. Each fact shows the words or the photo behind it. */
export function ReadingSection({ house, fields, onLabel }: Props & { onLabel: () => void }) {
  const { reading } = house;
  const words = texts().home.reading;
  const { data: model } = useModel();
  const { mutate, isPending, error } = useReading(house.id);
  const isBusy = reading.state !== "idle";
  const isRead = reading.texts.some(({ read }) => read) || reading.photos.looked !== null;
  const news = newsOf(reading);
  const problem = error?.message ?? (reading.problem && write(reading.problem));
  return (
    <section aria-labelledby="reading">
      <h3 id="reading">{words.title}</h3>
      {reading.texts.length === 0 && <p>{words.noText}</p>}
      {(reading.texts.length > 0 || reading.photos.looked !== null || reading.corrections.length > 0) && (
        <details>
          <summary>{words.eachFact}</summary>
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
      {!isBusy && (isRead || news.length > 0) && (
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
                  <b className="tag">{words.newTag}</b> {upperFirst(news.join(", and "))}.{words.readsOnlyNew}
                </>
              ) : (
                words.nothingNew(formatDate(lastRead(reading)))
              )}
            </small>
          )}
          {model && !model.is_on && <small>{texts().home.modelOff}</small>}
        </p>
      )}
      {problem && <p role="alert">{problem}</p>}
      {isRead && <small>{words.checked}</small>}
      {isRead && (
        <p>
          <button onClick={onLabel}>{words.label}</button>
        </p>
      )}
    </section>
  );
}

/** What the model has not read or seen yet, in words. */
function newsOf({ texts: all, has_new_text: hasNewText, photos }: House["reading"]): string[] {
  const words = texts().home.reading.news;
  const isTextNew = all.some(({ read, is_old: isOld }) => !read || isOld);
  return [
    ...(hasNewText ? [isTextNew ? words.newText : words.looking] : []),
    ...(photos.has_new ? [words.photos] : []),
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
  const words = texts().home.reading;
  return (
    <>
      {!isOnly && <h4>{sourceName(text.source)}</h4>}
      {!read && !isOnly && <p>{words.notReadYet}</p>}
      {read && facts.length === 0 && <p>{words.noneOfTheFacts}</p>}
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
          <span className="unknown">{words.notInText}</span>{" "}
          {notStated.map((one) => lowerFirst(write(one))).join(", ")}.
        </p>
      )}
      {unverified.length > 0 && (
        <p>
          <span className="unknown">{words.noRealQuote}</span>{" "}
          {unverified.map((one) => lowerFirst(write(one))).join(", ")}.
        </p>
      )}
      {changes.map(({ since, removed, added }, index) => (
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
            {texts().home.registers.readBy(formatDate(read), text.model ?? "")}
            {text.is_old && words.textChanged}
          </small>
        </p>
      )}
    </>
  );
}

function FactRow({ fact, house, field }: { fact: Fact; house: House; field: Field | undefined }) {
  const words = texts().home.reading;
  const attic = fact.key === "unused_attic" ? house.surroundings.buildings?.found?.used_attic : undefined;
  const isCorrected = house.reading.corrections.some(({ key }) => key === fact.key);
  const value = formatValue({ unit: field?.unit ?? "" }, fact.value);
  return (
    <tr>
      <th scope="row">
        {write(fact.label)}
        <q lang="da">{fact.quote}</q>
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

/** What the user says about the facts. It counts, also when the model reads the text again. */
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
