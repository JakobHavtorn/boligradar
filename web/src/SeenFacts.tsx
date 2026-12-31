import type { Field, House, SeenFact } from "./api";
import { FactForm } from "./FactForm";
import { formatDate, formatValue } from "./format";
import { lowerFirst } from "./unknown";

/** What a model saw in the photos, for the facts that no text states. Each fact shows its photo. */
export function SeenFacts({ house, fields }: { house: House; fields: Map<string, Field> }) {
  const { offered, shown, looked, model, seen, not_seen: notSeen } = house.reading.photos;
  if (!looked) return null;
  return (
    <>
      <h4>From the photos</h4>
      <p>
        <small>Less certain than the text. Select a photo to see it larger.</small>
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
          <span className="unknown">Not in the photos:</span> {notSeen.map(lowerFirst).join(", ")}.
        </p>
      )}
      <p>
        <small>
          Seen on {formatDate(looked)} by {model}, in {shown} of {Math.max(offered, shown)} photos.
        </small>
      </p>
    </>
  );
}

function Seen({ fact, house, field }: { fact: SeenFact; house: House; field: Field | undefined }) {
  const { label, photo, caption, counts, confidence, quote } = fact;
  const value = formatValue({ unit: field?.unit ?? "" }, fact.value);
  return (
    <li>
      {photo ? (
        <a href={photo} target="_blank" rel="noreferrer">
          <img src={photo} alt={`What shows ${lowerFirst(label)}${caption ? `: ${caption}` : ""}`} />
        </a>
      ) : (
        <span className="unknown">The photo is gone</span>
      )}
      <div>
        <span>{label}</span>
        <b>{counts ? <span className="read seen">{value}</span> : <del>{value}</del>}</b>
        {quote && <q lang="da">{quote}</q>}
        {!counts && <small>Something better states this fact</small>}
        {confidence === "low" && <small>The model is not sure</small>}
        {field && counts && <FactForm home={house.id} field={field} value={fact.value} />}
      </div>
    </li>
  );
}
