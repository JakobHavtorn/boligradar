import type { Field, PlaceKind, StopPlace, Travel, TravelMode, Trip, WayMode } from "./api";
import { formatNumber } from "./format";
import { isNameFree, withNumber } from "./names";
import { texts } from "./texts";

/** The stop that is the home itself. */
export const HOME = "home";

export const KIND_NAMES: Record<PlaceKind, string> = {
  shop: "Supermarket",
  school: "School",
  daycare: "Daycare",
  station: "Station",
};

export const MODE_NAMES: Record<TravelMode, string> = {
  auto: "By bike, or by car when it is far",
  bike: "By bike",
  car: "By car",
  walk: "On foot",
  transit: "By public transport",
};

const PLACE_FIELD = /_distance$/;

/** Whether a field stands with the trips, and not with the other values of a home. */
export const isTravelField = ({ key }: Pick<Field, "key">) =>
  PLACE_FIELD.test(key) || key === "weekly_travel" || key === "longest_trip";

export const isDistance = ({ key }: Pick<Field, "key">) => PLACE_FIELD.test(key);

/** The kind of place that a distance is about, such as "supermarket". */
export const placeOf = ({ label }: Pick<Field, "label">) => label.replace("Distance to ", "");

/** What the route planner knows, in the language of the page. */
export const wayNames = (): Record<WayMode, string> => texts().home.trips.ways;

/** "07:41:00" as "07:41". */
export const clockOf = (time: string) => time.slice(0, 5);

/** A time in whole minutes. Nothing takes no time. */
export const minutesOf = (value: number) => `${formatNumber(Math.max(1, Math.round(value)))} min`;

export const nameOfStop = (stop: string) => (stop === HOME ? texts().home.trips.theHome : stop);

/** Whether a place can have this name. `at` is the place itself, if it is there already. */
export const canBeCalled = (places: StopPlace[], name: string, at: number | null = null) =>
  name !== "" && name.toLowerCase() !== HOME && name.length <= 40 && isNameFree(places, name, at);

/** The trips that stop at a place. */
export const tripsTo = ({ trips }: Travel, place: string) =>
  trips.filter((trip) => trip.stops.includes(place));

/** Changes a place. The trips follow its name. */
export function changePlace(travel: Travel, at: number, changed: StopPlace): Travel {
  const old = travel.places[at]?.name;
  const rename = (stop: string) => (stop === old ? changed.name : stop);
  return {
    ...travel,
    places: travel.places.with(at, changed),
    trips: travel.trips.map((trip) => ({ ...trip, stops: trip.stops.map(rename) })),
  };
}

/** Removes a place, and with it the trips that stop there. */
export const removePlace = (travel: Travel, place: string): Travel => ({
  ...travel,
  places: travel.places.filter((one) => one.name !== place),
  trips: travel.trips.filter((trip) => !trip.stops.includes(place)),
});

/** A first trip: from the home to a place. Null when there is nowhere to go, or nobody to go there. */
export function newTrip(travel: Travel, people: string[]): Trip | null {
  const place = travel.places.find(({ name }) => tripsTo(travel, name).length === 0) ?? travel.places[0];
  const [person] = people;
  if (!place || person === undefined) return null;
  return {
    name: withNumber(travel.trips, `Home to ${place.name}`),
    people: [person],
    stops: [HOME, place.name],
    times_per_week: 5,
    mode: "auto",
    bike_max_km: null,
    arrive_by: "08:00",
  };
}

/** The same trip in the other direction. */
export const wayBack = (travel: Travel, trip: Trip): Trip => ({
  ...trip,
  name: withNumber(travel.trips, `${trip.name}, back`),
  stops: trip.stops.toReversed(),
});

/** Where a trip can stop at one point of the way: not where it is just before or after. */
export const stopsFor = (travel: Travel, stops: string[], at: number): string[] =>
  [HOME, ...travel.places.map(({ name }) => name)].filter(
    (name) => name !== stops[at - 1] && name !== stops[at + 1],
  );

/** Whether the trip still makes sense without one of its stops. */
export const canLeaveOut = (stops: string[], at: number) =>
  stops.length > 2 && (at === 0 || at === stops.length - 1 || stops[at - 1] !== stops[at + 1]);
