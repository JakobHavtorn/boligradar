import type { Travel, TravelMode, Trip } from "../api";
import { isNameFree } from "../names";
import { canLeaveOut, clockOf, HOME, MODE_NAMES, nameOfStop, stopsFor } from "../travel";
import { AddMenu } from "./AddMenu";
import { NumberField } from "./NumberField";
import { RemoveButton } from "./RemoveButton";
import { TextField } from "./TextField";

interface Props {
  trip: Trip;
  at: number;
  travel: Travel;
  people: string[];
  onChange: (trip: Trip) => void;
  onAddWayBack: () => void;
  onRemove: () => void;
}

const MOST_STOPS = 8;

/** One trip: its stops in order, who goes, how often, and how. */
export function TripBox({ trip, at, travel, people, onChange, onAddWayBack, onRemove }: Props) {
  const { stops } = trip;
  // Someone who left the settings still shows, so that the user can take them out.
  const household = [...new Set([...people, ...trip.people])];
  const options = (names: string[]) =>
    names.map((name) => (
      <option key={name} value={name}>
        {name === HOME ? "The home" : name}
      </option>
    ));
  return (
    <div className="box" role="group" aria-label={`Trip ${trip.name}`}>
      <div className="row">
        <TextField
          label="Name of the trip"
          value={trip.name}
          isValid={(name) => name !== "" && name.length <= 60 && isNameFree(travel.trips, name, at)}
          onChange={(name) => {
            onChange({ ...trip, name });
          }}
        />
        <RemoveButton label={`Remove the trip ${trip.name}`} onRemove={onRemove} />
      </div>
      <ol className="stops">
        {stops.map((stop, index) => (
          <li key={index}>
            <span className="row">
              <select
                aria-label={`Stop ${index + 1}`}
                value={stop}
                onChange={(event) => {
                  onChange({ ...trip, stops: stops.with(index, event.target.value) });
                }}
              >
                {options(stopsFor(travel, stops, index))}
              </select>
              {canLeaveOut(stops, index) && (
                <RemoveButton
                  label={`Remove stop ${index + 1}, ${nameOfStop(stop)}`}
                  onRemove={() => {
                    onChange({ ...trip, stops: stops.toSpliced(index, 1) });
                  }}
                />
              )}
            </span>
          </li>
        ))}
        {stops.length < MOST_STOPS && (
          <li>
            <AddMenu
              label="Add a stop"
              onAdd={(stop) => {
                onChange({ ...trip, stops: [...stops, stop] });
              }}
            >
              {options(stopsFor(travel, stops, stops.length))}
            </AddMenu>
          </li>
        )}
      </ol>
      <div className="row" role="group" aria-label="Who goes">
        {household.map((person) => (
          <button
            key={person}
            aria-pressed={trip.people.includes(person)}
            title={
              trip.people.length === 1 && trip.people[0] === person ? "A trip needs a person" : undefined
            }
            onClick={() => {
              const chosen = household.filter((one) => trip.people.includes(one) !== (one === person));
              if (chosen.length > 0) onChange({ ...trip, people: chosen });
            }}
          >
            {person}
          </button>
        ))}
      </div>
      <div className="row often">
        <NumberField
          label="Times a week"
          value={trip.times_per_week}
          unit={trip.times_per_week === 1 ? "time a week" : "times a week"}
          step={1}
          least={0.1}
          onChange={(times) => {
            if (times !== null) onChange({ ...trip, times_per_week: Math.min(50, times) });
          }}
        />
        <select
          aria-label="How"
          value={trip.mode}
          onChange={(event) => {
            onChange({ ...trip, mode: event.target.value as TravelMode });
          }}
        >
          {Object.entries(MODE_NAMES).map(([mode, name]) => (
            <option key={mode} value={mode}>
              {name}
            </option>
          ))}
        </select>
      </div>
      <div className="row effect">
        {trip.mode === "transit" ? (
          <label className="row">
            <small>Arrive by</small>
            <input
              type="time"
              aria-label="Arrive by, on a normal weekday"
              value={clockOf(trip.arrive_by)}
              required
              onChange={(event) => {
                if (event.target.value) onChange({ ...trip, arrive_by: event.target.value });
              }}
            />
          </label>
        ) : trip.mode === "auto" ? (
          <span className="row">
            <small>Bike up to</small>
            <NumberField
              label="Bike up to, for this trip"
              value={trip.bike_max_km}
              unit="km"
              step={1}
              emptyText={String(travel.bike_max_km)}
              startAt={travel.bike_max_km}
              onChange={(bike_max_km) => {
                onChange({ ...trip, bike_max_km });
              }}
            />
          </span>
        ) : (
          <span />
        )}
        <button onClick={onAddWayBack}>Add the way back</button>
      </div>
    </div>
  );
}
