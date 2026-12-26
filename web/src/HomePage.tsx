import { useHome } from "./api";
import { formatArea, formatKroner, formatNumber, HOME_TYPE_NAMES } from "./format";
import { useShortcuts } from "./shortcuts";
import { Stated } from "./Unknown";

export function HomePage({ id, onBack }: { id: number; onBack: () => void }) {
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
            <div>
              <dt>Price</dt>
              <dd>
                <Stated value={home.price} as={formatKroner} />
              </dd>
            </div>
            <div>
              <dt>Living area</dt>
              <dd>
                <Stated value={home.living_area} as={formatArea} />
              </dd>
            </div>
            <div>
              <dt>Rooms</dt>
              <dd>
                <Stated value={home.rooms} as={formatNumber} />
              </dd>
            </div>
          </dl>
        </>
      )}
    </main>
  );
}
