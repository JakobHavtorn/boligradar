import { useState } from "react";

import { useRoutes, type House } from "../api";
import { useMapFile } from "./api";
import { LazyMap } from "./LazyMap";

/**
 * A small map with one home, and the places and ways of its trips.
 * Without a known position there is no map, because a wrong place is worse.
 */
export function HomeMap({ search, house }: { search: number; house: House }) {
  const { state } = useMapFile();
  const { data: routes } = useRoutes(search, house);
  const [showsTrips, setShowsTrips] = useState(false);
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
        spots={house.travel?.spots}
        routes={routes}
        fits={showsTrips ? "all" : "homes"}
        chosen={id}
        build={state.installed?.build ?? null}
        credits={position.source === null ? [credit] : []}
        isInPage
      />
      {house.travel && (
        <button
          onClick={() => {
            setShowsTrips(!showsTrips);
          }}
        >
          {showsTrips ? "Show the home" : "Show all trips"}
        </button>
      )}
      {!state.installed && <small>Open the map of a search to download the streets.</small>}
    </div>
  );
}
