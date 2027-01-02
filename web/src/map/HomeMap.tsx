import { useRoutes, type House } from "../api";
import { useMapFile } from "./api";
import { LazyMap } from "./LazyMap";
import type { Fit } from "./MapCanvas";
import type { Spot } from "./pins";
import { texts } from "../texts";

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
  const words = texts().home.maps;
  if (!position) return <p>{words.noPosition}</p>;
  if (!state) return null;
  const { id, street, postcode, city, score, perhaps_gone } = house;
  const point: [number, number] = [position.longitude, position.latitude];
  return (
    <div className="home-map">
      <LazyMap
        label={words.with(street)}
        places={[{ id, street, postcode, city, score, perhaps_gone, point }]}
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
          {fits === "homes" ? words.showAll : words.showHome}
        </button>
      )}
      {!state.installed && <small>{words.download}</small>}
    </div>
  );
}
