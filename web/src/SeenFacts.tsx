import type { Field, House, SeenFact } from "./api";
import { FactForm } from "./FactForm";
import { formatDate, formatValue } from "./format";
import { texts } from "./texts";
import { lowerFirst } from "./unknown";
import { write } from "./texts";

/** What a model saw in the photos, for the facts that no text states. Each fact shows its photo. */
export function SeenFacts({ house, fields }: { house: House; fields: Map<string, Field> }) {
  const { offered, shown, looked, model, seen, not_seen: notSeen } = house.reading.photos;
  const words = texts().home.reading.seen;
  if (!looked) return null;
  return (
    <>
      <h4>{words.title}</h4>
      <p>
        <small>{words.lessCertain}</small>
      </p>
      {seen.length > 0 && (
        <ul className="seen-facts">
          {seen.map((fact) => (
            <Seen key={fact.key} fact={fact} house={house} field={fields.get(fact.key)} />
          ))}
        </ul>
      )}
      {notSeen.length > 0 && (
        <p>
          <span className="unknown">{words.notInPhotos}</span>{" "}
          {notSeen.map((one) => lowerFirst(write(one))).join(", ")}.
        </p>
      )}
      <p>
        <small>
          {texts().home.registers.seenBy(formatDate(looked), model ?? "", shown, Math.max(offered, shown))}
        </small>
      </p>
    </>
  );
}

function Seen({ fact, house, field }: { fact: SeenFact; house: House; field: Field | undefined }) {
  const { label, photo, caption, counts, confidence, quote } = fact;
  const words = texts().home.reading.seen;
  const value = formatValue({ unit: field?.unit ?? "" }, fact.value);
  return (
    <li>
      {photo ? (
        <a href={photo} target="_blank" rel="noreferrer">
          <img
            src={photo}
            alt={`${words.whatShows} ${lowerFirst(write(label))}${caption ? `: ${caption}` : ""}`}
          />
        </a>
      ) : (
        <span className="unknown">{words.photoGone}</span>
      )}
      <div>
        <span>{write(label)}</span>
        <b>{counts ? <span className="read seen">{value}</span> : <del>{value}</del>}</b>
        {quote && <q lang="da">{quote}</q>}
        {!counts && <small>{words.somethingBetter}</small>}
        {confidence === "low" && <small>{texts().home.reading.notSure}</small>}
        {field && counts && <FactForm home={house.id} field={field} value={fact.value} />}
      </div>
    </li>
  );
}
