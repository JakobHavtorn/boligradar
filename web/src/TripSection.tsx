import { usePlaceChoice, type ChosenPlace, type House, type TripOfHome, type Way } from "./api";
import { formatNumber } from "./format";
import { nameOfStop, WAY_NAMES } from "./travel";
import { upperFirst } from "./unknown";

const minutes = (value: number) => `${formatNumber(Math.max(1, Math.round(value)))} min`;

/** Each trip of the search from this home, and the places that Boligradar chose for it. */
export function TripSection({ search, house }: { search: number; house: House }) {
  const { travel } = house;
  if (!travel) return null;
  return (
    <>
      <table className="lines">
        <tbody>
          {travel.trips.map((trip) => (
            <tr key={trip.name}>
              <th scope="row">
                {trip.name}
                <small>{upperFirst(trip.stops.map(nameOfStop).join(", "))}</small>
              </th>
              <td>
                <TripTime trip={trip} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {travel.trips.some(({ way }) => way?.mode === "car") && <small>Times by car are without queues.</small>}
      {travel.chosen.map((place) => (
        <ChosenBox key={place.place} search={search} house={house.id} chosen={place} />
      ))}
    </>
  );
}

function TripTime({ trip }: { trip: TripOfHome }) {
  const { way, other } = trip;
  if (!way) return <span className="unknown">No route</span>;
  const people = trip.people.length > 1 ? `, ${trip.people.length} people` : "";
  return (
    <>
      {describe(way)}
      <small>
        {formatNumber(way.km)} km, {formatNumber(trip.times_per_week)} times a week{people}:{" "}
        {minutes(trip.weekly)}
      </small>
      {way.ferry && <small>With a ferry. The wait is not counted.</small>}
      {other && <small>{describe(other)}</small>}
    </>
  );
}

const describe = ({ mode, minutes: time }: Way) => `${minutes(time)} ${WAY_NAMES[mode]}`;

const REASONS: Record<ChosenPlace["reason"], string> = {
  closest: "The closest to the home on foot.",
  on_the_way: "The best on the way, for all trips together.",
  by_user: "Your choice for this home.",
};

const nameOf = ({ name }: { name: string }) => name || "A place without a name";

/** The real place behind one such as "daycare", and what the user can choose instead. */
function ChosenBox({ search, house, chosen }: { search: number; house: number; chosen: ChosenPlace }) {
  const choice = usePlaceChoice(search, house, chosen.place);
  const isGiven = chosen.kind === "school" || chosen.kind === "daycare";
  return (
    <div className="chosen-place" role="group" aria-label={chosen.place}>
      <p>
        {chosen.place}: <b>{nameOf(chosen)}</b>
        <small>
          {REASONS[chosen.reason]}{" "}
          {chosen.reason === "by_user" && (
            <button
              className="link"
              onClick={() => {
                choice.mutate(null);
              }}
            >
              Let Boligradar choose
            </button>
          )}
        </small>
      </p>
      {chosen.options.length > 0 && (
        <ul>
          {chosen.options.map((option) => (
            <li key={option.point.join()} className="row spread">
              <span>
                {nameOf(option)} <small>{describeDifference(option.difference)}</small>
              </span>
              <button
                onClick={() => {
                  choice.mutate({ name: option.name, point: option.point });
                }}
              >
                Use this one
              </button>
            </li>
          ))}
        </ul>
      )}
      {isGiven && <small>The municipality decides who gets a place. A place here is not guaranteed.</small>}
      {choice.error && <p role="alert">Cannot store the choice. {choice.error.message}</p>}
    </div>
  );
}

function describeDifference(difference: number | null): string {
  if (difference === null) return "no route";
  const rounded = Math.round(difference);
  if (rounded === 0) return "the same time";
  return `${formatNumber(Math.abs(rounded))} min a week ${rounded > 0 ? "more" : "less"}`;
}
