import { Dialog } from "../Dialog";
import type { StopPlace } from "../api";
import { texts } from "../texts";
import { useMapFile, type Point } from "./api";
import { LazyMap } from "./LazyMap";
import type { Spot } from "./pins";

interface Props {
  places: StopPlace[];
  onChoose: (point: Point) => void;
  onClose: () => void;
}

export const spotsOf = (places: StopPlace[]): Spot[] =>
  places.flatMap(({ name, point }) => (point ? [{ id: name, name, point }] : []));

/** A map in a dialog, where the user clicks on a place. */
export function PlaceMap({ places, onChoose, onClose }: Props) {
  const { state } = useMapFile();
  const said = texts().map.place;
  return (
    <Dialog className="place-map" onClose={onClose} aria-labelledby="place-map-title">
      <div className="row spread">
        <h2 id="place-map-title">{said.title}</h2>
        <button
          type="button"
          onClick={({ currentTarget }) => {
            currentTarget.closest("dialog")?.close();
          }}
        >
          {said.cancel}
        </button>
      </div>
      {state && (
        <LazyMap
          label={said.label}
          places={[]}
          regions={[]}
          spots={spotsOf(places)}
          chosen={null}
          build={state.installed?.build ?? null}
          credits={[]}
          memory="place"
          onSpot={onChoose}
        />
      )}
      {state && !state.installed && <small>{said.downloadFirst}</small>}
    </Dialog>
  );
}
