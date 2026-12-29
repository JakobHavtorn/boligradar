import { useEffect, useRef } from "react";

import type { StopPlace } from "../api";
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
  const dialog = useRef<HTMLDialogElement>(null);
  const { state } = useMapFile();
  useEffect(() => {
    dialog.current?.showModal();
  }, []);
  return (
    <dialog ref={dialog} className="place-map" onClose={onClose} aria-labelledby="place-map-title">
      <div className="row spread">
        <h2 id="place-map-title">Click where the place is</h2>
        <button
          type="button"
          onClick={() => {
            dialog.current?.close();
          }}
        >
          Cancel
        </button>
      </div>
      {state && (
        <LazyMap
          label="Map to choose a place"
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
      {state && !state.installed && <small>Open the map of a search to download the streets.</small>}
    </dialog>
  );
}
