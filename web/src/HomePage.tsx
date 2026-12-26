import { FieldValue } from "./FieldValue";
import { useHouse, type Field } from "./api";
import { HOME_TYPE_NAMES } from "./format";
import { Failures } from "./Failures";
import { Ratings } from "./Ratings";
import { ScoreBar } from "./ScoreBar";
import { ScoreDetails } from "./ScoreDetails";
import { useShortcuts } from "./shortcuts";

interface Props {
  /** The search that the user looks from. Its budget decides the loan. */
  search: number;
  id: number;
  fields: Map<string, Field>;
  onBack: () => void;
}

export function HomePage({ search, id, fields, onBack }: Props) {
  const { data: home, error } = useHouse(search, id);
  useShortcuts({ Escape: onBack });
  return (
    <main className="house">
      <div>
        <button onClick={onBack}>Back to the list</button>
      </div>
      {error && <p role="alert">Cannot open this home. {error.message}</p>}
      {home && (
        <>
          <div>
            <h1>{home.street}</h1>
            <p>
              {home.postcode} {home.city}
            </p>
          </div>
          {home.score && <ScoreBar score={home.score} />}
          <Failures failures={home.failures} fields={fields} />
          <Ratings search={search} house={home} />
          <ScoreDetails house={home} fields={fields} />
          <dl className="facts">
            <div>
              <dt>Type</dt>
              <dd>{HOME_TYPE_NAMES[home.home_type]}</dd>
            </div>
            {[...fields.values()].map((field) => (
              <div key={field.key}>
                <dt>{field.label}</dt>
                <dd>
                  <FieldValue field={field} value={home.values[field.key]} />
                </dd>
              </div>
            ))}
          </dl>
        </>
      )}
    </main>
  );
}
