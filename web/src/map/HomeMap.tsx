import type { House } from "../api";
import { useMapFile } from "./api";
import { LazyMap } from "./LazyMap";

/** A small map with one home. Without a known position there is no map, because a wrong place is worse. */
export function HomeMap({ house }: { house: House }) {
  const { state } = useMapFile();
  const { position, credit } = house.address;
  if (!position || !state) return null;
  const { id, street, postcode, city, score } = house;
  const point: [number, number] = [position.longitude, position.latitude];
  return (
    <div className="home-map">
      <LazyMap
        label={`Map with ${street}`}
        places={[{ id, street, postcode, city, score, point }]}
        regions={[]}
        chosen={id}
        build={state.installed?.build ?? null}
        credits={position.source === null ? [credit] : []}
        isInPage
      />
      {!state.installed && <small>Open the map of a search to download the streets.</small>}
    </div>
  );
}
