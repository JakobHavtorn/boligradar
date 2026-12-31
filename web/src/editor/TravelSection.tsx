import type { PlaceKind, StopPlace, Travel } from "../api";
import { withNumber } from "../names";
import { RoadBar } from "../RoadBar";
import { changePlace, KIND_NAMES, newTrip, removePlace, tripsTo, wayBack } from "../travel";
import { AddMenu } from "./AddMenu";
import { NewPlaceBox } from "./NewPlaceBox";
import { NumberField } from "./NumberField";
import { PlaceBox } from "./PlaceBox";
import { Section } from "./Section";
import { TripBox } from "./TripBox";
import { useState } from "react";

interface Props {
  travel: Travel;
  /** The names of the household, from the settings. */
  people: string[];
  onChange: (travel: Travel) => void;
  /** Gives the focus to the last box that fits the selector. */
  onAdd: (selector: string) => void;
}

const FIXED = "fixed";

/** Where the household goes each week, and how. */
export function TravelSection({ travel, people, onChange, onAdd }: Props) {
  // A fixed place joins the search once it has a position.
  const [isAdding, setIsAdding] = useState(false);
  const { places, trips } = travel;
  const trip = newTrip(travel, people);
  const addPlace = (kind: string) => {
    if (kind === FIXED) {
      setIsAdding(true);
      return;
    }
    onAdd(".places .box");
    const name = withNumber(places, KIND_NAMES[kind as PlaceKind]);
    const place: StopPlace = {
      name,
      address: "",
      point: null,
      kind: kind as PlaceKind,
      on_the_way: false,
      in_district: false,
    };
    onChange({ ...travel, places: [...places, place] });
  };
  return (
    <Section
      title="Places and trips"
      text="The time that the household needs to get around."
      action={
        <span className="row">
          <AddMenu label="Add a place" onAdd={addPlace}>
            <option value={FIXED}>A fixed place, such as work</option>
            <optgroup label="The best one for each home">
              {Object.entries(KIND_NAMES).map(([kind, name]) => (
                <option key={kind} value={kind}>
                  {name}
                </option>
              ))}
            </optgroup>
          </AddMenu>
          {trip && (
            <button
              onClick={() => {
                onAdd('.trips [aria-label^="Trip"]');
                onChange({ ...travel, trips: [...trips, trip] });
              }}
            >
              Add a trip
            </button>
          )}
        </span>
      }
    >
      <div className="travel-roads">
        <RoadBar />
        {people.length === 0 && (
          <small>A trip needs a person. Add the names of the household to `people` in the settings.</small>
        )}
      </div>
      <div className="boxes places">
        {places.map((place, index) => (
          <PlaceBox
            key={index}
            place={place}
            places={places}
            at={index}
            trips={tripsTo(travel, place.name)}
            onChange={(changed) => {
              onChange(changePlace(travel, index, changed));
            }}
            onRemove={() => {
              onChange(removePlace(travel, place.name));
            }}
          />
        ))}
        {isAdding && (
          <NewPlaceBox
            places={places}
            onAdd={(place) => {
              setIsAdding(false);
              onChange({ ...travel, places: [...places, place] });
            }}
            onCancel={() => {
              setIsAdding(false);
            }}
          />
        )}
      </div>
      <div className="boxes trips">
        {trips.map((one, index) => (
          <TripBox
            key={index}
            trip={one}
            at={index}
            travel={travel}
            people={people}
            onChange={(changed) => {
              onChange({ ...travel, trips: trips.with(index, changed) });
            }}
            onAddWayBack={() => {
              onChange({ ...travel, trips: trips.toSpliced(index + 1, 0, wayBack(travel, one)) });
            }}
            onRemove={() => {
              onChange({ ...travel, trips: trips.toSpliced(index, 1) });
            }}
          />
        ))}
        {trips.length > 0 && <HowBox travel={travel} onChange={onChange} />}
      </div>
    </Section>
  );
}

/** What counts for all trips. */
function HowBox({ travel, onChange }: Pick<Props, "travel" | "onChange">) {
  const number = (
    label: string,
    key: "bike_max_km" | "bike_speed" | "car_overhead_min",
    unit: string,
    least: number,
    most: number,
  ) => (
    <div className="row spread">
      <span>{label}</span>
      <NumberField
        label={label}
        value={travel[key]}
        unit={unit}
        step={1}
        least={least}
        onChange={(value) => {
          if (value !== null) onChange({ ...travel, [key]: Math.min(most, value) });
        }}
      />
    </div>
  );
  return (
    <div className="box" role="group" aria-label="All trips">
      <b>All trips</b>
      {number("Take the bike up to", "bike_max_km", "km", 0, 200)}
      {number("Speed of the bike on a flat road", "bike_speed", "km/h", 8, 45)}
      {number("Park and walk, for each drive", "car_overhead_min", "min", 0, 60)}
    </div>
  );
}
