import { useState } from "react";

import type { StopPlace, Trip } from "../api";
import { canBeCalled, KIND_NAMES } from "../travel";
import { PlaceFinder } from "./PlaceFinder";
import { RemoveButton } from "./RemoveButton";
import { TextField } from "./TextField";

interface Props {
  place: StopPlace;
  places: StopPlace[];
  at: number;
  /** Those that stop here. */
  trips: Trip[];
  onChange: (place: StopPlace) => void;
  onRemove: () => void;
}

/** One place: where it is, or how Boligradar chooses it for each home. */
export function PlaceBox({ place, places, at, trips, onChange, onRemove }: Props) {
  const [isMoving, setIsMoving] = useState(false);
  const [isLeaving, setIsLeaving] = useState(false);
  return (
    <div className="box" role="group" aria-label={`Place ${place.name}`}>
      <div className="row">
        <TextField
          label="Name of the place"
          value={place.name}
          isValid={(name) => canBeCalled(places, name, at)}
          onChange={(name) => {
            onChange({ ...place, name });
          }}
        />
        {place.kind && <small>{KIND_NAMES[place.kind]}</small>}
        <RemoveButton
          label={`Remove the place ${place.name}`}
          onRemove={
            trips.length > 0
              ? () => {
                  setIsLeaving(true);
                }
              : onRemove
          }
        />
      </div>
      {isLeaving && trips.length > 0 && (
        <div role="alert" className="row">
          <span>{describeTrips(trips)}</span>
          <button onClick={onRemove}>Remove all</button>
          <button
            onClick={() => {
              setIsLeaving(false);
            }}
          >
            Keep
          </button>
        </div>
      )}
      {place.kind ? (
        <select
          aria-label={`Which ${KIND_NAMES[place.kind].toLowerCase()}`}
          value={place.in_district ? "district" : place.on_the_way ? "on_the_way" : "closest"}
          onChange={(event) => {
            const chosen = event.target.value;
            onChange({ ...place, on_the_way: chosen === "on_the_way", in_district: chosen === "district" });
          }}
        >
          <option value="closest">The closest to the home</option>
          <option value="on_the_way">The best on the way</option>
          {place.kind === "school" && <option value="district">The school of the district</option>}
        </select>
      ) : isMoving ? (
        <PlaceFinder
          places={places}
          onFind={(found) => {
            setIsMoving(false);
            onChange({ ...place, ...found });
          }}
          onCancel={() => {
            setIsMoving(false);
          }}
        />
      ) : (
        <div className="row spread">
          <small>{place.address || "A point on the map"}</small>
          <button
            onClick={() => {
              setIsMoving(true);
            }}
          >
            Move
          </button>
        </div>
      )}
    </div>
  );
}

const names = new Intl.ListFormat("en", { type: "conjunction" });

function describeTrips(trips: Trip[]): string {
  const which = names.format(trips.map(({ name }) => `“${name}”`));
  return trips.length === 1
    ? `The trip ${which} stops here, and goes too.`
    : `The trips ${which} stop here, and go too.`;
}
