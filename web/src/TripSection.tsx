import { usePlaceChoice, type ChosenPlace, type House, type TripOfHome, type Way } from "./api";
import { formatNumber } from "./format";
import { texts } from "./texts";
import { clockOf, minutesOf, nameOfStop, wayNames } from "./travel";
import { upperFirst } from "./unknown";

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
      {travel.trips.some(({ way }) => way?.mode === "car") && (
        <small>{texts().home.trips.withoutQueues}</small>
      )}
      {travel.chosen.map((place) => (
        <ChosenBox key={place.place} search={search} house={house.id} chosen={place} />
      ))}
    </>
  );
}

function TripTime({ trip }: { trip: TripOfHome }) {
  const { way, other } = trip;
  const words = texts().home.trips;
  if (!way) return <span className="unknown">{words.noRoute}</span>;
  const people = trip.people.length > 1 ? words.people(trip.people.length) : "";
  return (
    <>
      {describe(way)}
      <small>
        {words.perWeek(
          formatNumber(way.km),
          formatNumber(trip.times_per_week),
          people,
          minutesOf(trip.weekly),
        )}
      </small>
      {way.mode === "transit" && (
        <small>{words.transit(clockOf(way.leaves ?? ""), clockOf(trip.arrive_by), way.walk_only)}</small>
      )}
      {way.ferry && <small>{words.ferry}</small>}
      {other && <small>{describe(other)}</small>}
    </>
  );
}

const describe = ({ mode, minutes: time, walk_only }: Way) => {
  const names = wayNames();
  return `${minutesOf(time)} ${walk_only ? names.walk : names[mode]}`;
};

const nameOf = ({ name }: { name: string }) => name || texts().home.trips.withoutName;

/** The real place behind one such as "daycare", and what the user can choose instead. */
function ChosenBox({ search, house, chosen }: { search: number; house: number; chosen: ChosenPlace }) {
  const choice = usePlaceChoice(search, house, chosen.place);
  const words = texts().home.trips;
  const isGiven = chosen.kind === "school" || chosen.kind === "daycare";
  return (
    <div className="chosen-place" role="group" aria-label={chosen.place}>
      <p>
        {chosen.place}: <b>{nameOf(chosen)}</b>
        <small>
          {words.reasons[chosen.reason]}{" "}
          {chosen.reason === "by_user" && (
            <button
              className="link"
              onClick={() => {
                choice.mutate(null);
              }}
            >
              {words.letChoose}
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
                {words.useThis}
              </button>
            </li>
          ))}
        </ul>
      )}
      {isGiven && <small>{words.notGuaranteed}</small>}
      {choice.error && <p role="alert">{words.cannotStore(choice.error.message)}</p>}
    </div>
  );
}

function describeDifference(difference: number | null): string {
  const words = texts().home.trips.difference;
  if (difference === null) return words.none;
  const rounded = Math.round(difference);
  if (rounded === 0) return words.same;
  const minutes = formatNumber(Math.abs(rounded));
  return rounded > 0 ? words.more(minutes) : words.less(minutes);
}
