import { useRoutes, type House } from "../api";
import { useMapFile } from "./api";
import { LazyMap } from "./LazyMap";
import type { Fit } from "./MapCanvas";
import type { Spot } from "./pins";

interface Props {
  search: number;
  house: House;
  /** The places near the home, and those of its trips. */
  spots: Spot[];
  fits: Fit;
  /** The place that stands out. */
  pointed: string | null;
  onFit: (fits: Fit) => void;
  onPoint: (spot: string | null) => void;
}

/**
 * A map with one home, and the places and ways around it.
 * Without a known position there is no map, because a wrong place is worse.
 */
export function HomeMap({ search, house, spots, fits, pointed, onFit, onPoint }: Props) {
  const { state } = useMapFile();
  const { data: routes } = useRoutes(search, house);
  const { position, credit } = house.address;
  if (!position) return <p>We do not know where the home is on a map.</p>;
  if (!state) return null;
  const { id, street, postcode, city, score } = house;
  const point: [number, number] = [position.longitude, position.latitude];
  return (
    <div className="home-map">
      <LazyMap
        label={`Map with ${street}`}
        places={[{ id, street, postcode, city, score, point }]}
        regions={[]}
        spots={spots}
        pointedSpot={pointed}
        routes={routes}
        fits={fits}
        chosen={id}
        build={state.installed?.build ?? null}
        credits={position.source === null ? [credit] : []}
        isInPage
        onPointSpot={onPoint}
      />
      {(spots.length > 0 || house.travel) && (
        <button
          onClick={() => {
            onFit(fits === "homes" ? "all" : "homes");
          }}
        >
          {fits === "homes" ? "Show all places" : "Show the home"}
        </button>
      )}
      {!state.installed && <small>Open the map of a search to download the streets.</small>}
    </div>
  );
}
