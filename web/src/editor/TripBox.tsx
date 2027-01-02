import type { Travel, TravelMode, Trip } from "../api";
import { isNameFree } from "../names";
import { canLeaveOut, clockOf, HOME, modeNames, nameOfStop, stopsFor } from "../travel";
import { AddMenu } from "./AddMenu";
import { NumberField } from "./NumberField";
import { RemoveButton } from "./RemoveButton";
import { TextField } from "./TextField";
import { texts } from "../texts";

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
  const said = texts().editor.travel;
  // Someone who left the settings still shows, so that the user can take them out.
  const household = [...new Set([...people, ...trip.people])];
  const options = (names: string[]) =>
    names.map((name) => (
      <option key={name} value={name}>
        {name === HOME ? said.home : name}
      </option>
    ));
  return (
    <div className="box" role="group" aria-label={said.trip(trip.name)}>
      <div className="row">
        <TextField
          label={said.nameOfTrip}
          value={trip.name}
          isValid={(name) => name !== "" && name.length <= 60 && isNameFree(travel.trips, name, at)}
          onChange={(name) => {
            onChange({ ...trip, name });
          }}
        />
        <RemoveButton label={said.removeTrip(trip.name)} onRemove={onRemove} />
      </div>
      <ol className="stops">
        {stops.map((stop, index) => (
          <li key={index}>
            <span className="row">
              <select
                aria-label={said.stop(index + 1)}
                value={stop}
                onChange={(event) => {
                  onChange({ ...trip, stops: stops.with(index, event.target.value) });
                }}
              >
                {options(stopsFor(travel, stops, index))}
              </select>
              {canLeaveOut(stops, index) && (
                <RemoveButton
                  label={said.removeStop(index + 1, nameOfStop(stop))}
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
              label={said.addStop}
              onAdd={(stop) => {
                onChange({ ...trip, stops: [...stops, stop] });
              }}
            >
              {options(stopsFor(travel, stops, stops.length))}
            </AddMenu>
          </li>
        )}
      </ol>
      <div className="row" role="group" aria-label={said.whoGoes}>
        {household.map((person) => (
          <button
            key={person}
            aria-pressed={trip.people.includes(person)}
            title={
              trip.people.length === 1 && trip.people[0] === person ? said.needsOnePerson : undefined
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
          label={said.timesAWeek}
          value={trip.times_per_week}
          unit={trip.times_per_week === 1 ? said.timeAWeek : said.timesWeek}
          step={1}
          least={0.1}
          onChange={(times) => {
            if (times !== null) onChange({ ...trip, times_per_week: Math.min(50, times) });
          }}
        />
        <select
          aria-label={said.how}
          value={trip.mode}
          onChange={(event) => {
            onChange({ ...trip, mode: event.target.value as TravelMode });
          }}
        >
          {Object.entries(modeNames()).map(([mode, name]) => (
            <option key={mode} value={mode}>
              {name}
            </option>
          ))}
        </select>
      </div>
      <div className="row effect">
        {trip.mode === "transit" ? (
          <label className="row">
            <small>{said.arriveBy}</small>
            <input
              type="time"
              aria-label={said.arriveByHelp}
              value={clockOf(trip.arrive_by)}
              required
              onChange={(event) => {
                if (event.target.value) onChange({ ...trip, arrive_by: event.target.value });
              }}
            />
          </label>
        ) : trip.mode === "auto" ? (
          <span className="row">
            <small>{said.bikeUpTo}</small>
            <NumberField
              label={said.bikeUpToTrip}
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
        <button onClick={onAddWayBack}>{said.wayBack}</button>
      </div>
    </div>
  );
}
