import { useState } from "react";

import type { StopPlace, Trip } from "../api";
import { formatList } from "../format";
import { canBeCalled, kindNames } from "../travel";
import { PlaceFinder } from "./PlaceFinder";
import { RemoveButton } from "./RemoveButton";
import { TextField } from "./TextField";
import { texts } from "../texts";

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
  const said = texts().editor.travel;
  return (
    <div className="box" role="group" aria-label={said.place(place.name)}>
      <div className="row">
        <TextField
          label={said.nameOfPlace}
          value={place.name}
          isValid={(name) => canBeCalled(places, name, at)}
          onChange={(name) => {
            onChange({ ...place, name });
          }}
        />
        {place.kind && <small>{kindNames()[place.kind]}</small>}
        <RemoveButton
          label={said.removePlace(place.name)}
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
          <button onClick={onRemove}>{said.removeAll}</button>
          <button
            onClick={() => {
              setIsLeaving(false);
            }}
          >
            {said.keep}
          </button>
        </div>
      )}
      {place.kind ? (
        <select
          aria-label={said.whichKind(kindNames()[place.kind].toLowerCase())}
          value={place.in_district ? "district" : place.on_the_way ? "on_the_way" : "closest"}
          onChange={(event) => {
            const chosen = event.target.value;
            onChange({ ...place, on_the_way: chosen === "on_the_way", in_district: chosen === "district" });
          }}
        >
          <option value="closest">{said.closest}</option>
          <option value="on_the_way">{said.onTheWay}</option>
          {place.kind === "school" && <option value="district">{said.district}</option>}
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
          <small>{place.address || said.pointOnMap}</small>
          <button
            onClick={() => {
              setIsMoving(true);
            }}
          >
            {said.move}
          </button>
        </div>
      )}
    </div>
  );
}

function describeTrips(trips: Trip[]): string {
  const said = texts().editor.travel;
  const which = formatList(trips.map(({ name }) => `“${name}”`));
  return trips.length === 1 ? said.tripStops(which) : said.tripsStop(which);
}
