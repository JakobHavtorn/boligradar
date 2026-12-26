import { useHome, type Field } from "./api";
import { formatValue, HOME_TYPE_NAMES } from "./format";
import { useShortcuts } from "./shortcuts";
import { Stated } from "./Unknown";

interface Props {
  id: number;
  fields: Map<string, Field>;
  onBack: () => void;
}

export function HomePage({ id, fields, onBack }: Props) {
  const { data: home, error } = useHome(id);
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
          <dl className="facts">
            <div>
              <dt>Type</dt>
              <dd>{HOME_TYPE_NAMES[home.home_type]}</dd>
            </div>
            {[...fields.values()].map((field) => (
              <div key={field.key}>
                <dt>{field.label}</dt>
                <dd>
                  <Stated value={home.values[field.key] ?? null} as={(value) => formatValue(field, value)} />
                </dd>
              </div>
            ))}
          </dl>
        </>
      )}
    </main>
  );
}
