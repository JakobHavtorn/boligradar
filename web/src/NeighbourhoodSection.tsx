import { useMemo, useState } from "react";
import { write } from "./texts";

import type { Field, House, NearPlace } from "./api";
import { FieldValue } from "./FieldValue";
import { formatDate, formatNumber } from "./format";
import { Help } from "./Help";
import { HomeMap } from "./map/HomeMap";
import type { Fit } from "./map/MapCanvas";
import { useRoads } from "./roads";
import { isDistance, isTravelField, minutesOf, placeOf } from "./travel";
import { TripSection } from "./TripSection";
import { texts } from "./texts";
import { upperFirst, whyUnknown } from "./unknown";

interface Props {
  search: number;
  house: House;
  fields: Map<string, Field>;
}

/** A map with the home, its trips and the nearest place of each kind. The table and the map point at each other. */
export function NeighbourhoodSection({ search, house, fields }: Props) {
  const [pointed, setPointed] = useState<string | null>(null);
  const [fits, setFits] = useState<Fit>("homes");
  const kinds = [...fields.values()].filter(isDistance);
  const { near, travel } = house;
  const spots = useMemo(
    () => [
      ...near.flatMap(({ field, name, point }) =>
        point ? [{ id: field, name: name || nameOfKind(fields.get(field)), point }] : [],
      ),
      ...(travel?.spots.map((spot) => ({ id: `trip ${spot.name}`, ...spot })) ?? []),
    ],
    [near, travel, fields],
  );
  const shown = typeof fits === "object" ? fits.spot : null;
  return (
    <div className="columns">
      <HomeMap
        search={search}
        house={house}
        spots={spots}
        fits={fits}
        pointed={pointed ?? shown}
        onFit={setFits}
        onPoint={setPointed}
      />
      <div className="stacked">
        {travel && <TravelTimes house={house} fields={fields} />}
        <TripSection search={search} house={house} />
        {kinds.length > 0 && (
          <section aria-labelledby="nearest">
            <h3 id="nearest">
              {texts().home.neighbourhood.nearest}
              <Help of="the nearest places">{texts().home.neighbourhood.openStreetMap}</Help>
            </h3>
            <table className="lines nearest">
              <tbody>
                {kinds.map((field) => {
                  const { key } = field;
                  const place = near.find((one) => one.field === key);
                  return (
                    <tr
                      key={key}
                      className={(pointed ?? shown) === key ? "pointed" : undefined}
                      onMouseEnter={() => {
                        setPointed(key);
                      }}
                      onMouseLeave={() => {
                        setPointed(null);
                      }}
                    >
                      <th scope="row">
                        {place?.point ? (
                          <button
                            className="link"
                            aria-pressed={shown === key}
                            title={
                              shown === key
                                ? texts().home.maps.showHome
                                : texts().home.neighbourhood.showOnMap
                            }
                            onClick={() => {
                              setFits(shown === key ? "homes" : { spot: key });
                            }}
                          >
                            {nameOfKind(field)}
                          </button>
                        ) : (
                          nameOfKind(field)
                        )}{" "}
                        <span className="quiet">{place?.name}</span>
                      </th>
                      <td>
                        {place ? (
                          <>
                            {texts().home.neighbourhood.km(formatNumber(place.km))}
                            <span className="quiet">, {describeWay(place)}</span>
                            {place.ferry && <small>{texts().home.trips.ferry}</small>}
                          </>
                        ) : (
                          <span className="unknown">{upperFirst(whyUnknown(field, house))}</span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
            <LacksDaycares />
            <small>{texts().home.neighbourhood.credit}</small>
          </section>
        )}
        <SchoolDistrictSection house={house} />
      </div>
    </div>
  );
}

/** The public school whose district holds the home. Unknown is never "no school". */
export function SchoolDistrictSection({ house }: { house: House }) {
  const answer = house.surroundings.school_district;
  const districts = answer?.found?.districts;
  const words = texts().home.neighbourhood.school;
  return (
    <section aria-labelledby="school-district">
      <h3 id="school-district">
        {words.title}
        <Help of="the school district">{words.help}</Help>
      </h3>
      {!answer || !districts ? (
        <p className="unknown">{words.notChecked}</p>
      ) : districts.length === 0 ? (
        <p>{words.none}</p>
      ) : (
        <ul>
          {districts.map(({ school, first_grade, last_grade }) => (
            <li key={`${school} ${first_grade}`}>
              <b>{school}</b> <span className="quiet">{words.grades(first_grade, last_grade)}</span>
            </li>
          ))}
        </ul>
      )}
      {answer && (
        <small>
          {upperFirst(texts().home.registers.read(formatDate(answer.looked_up)))}. {answer.credit} (
          <a
            href="https://www.geodanmark.dk/home/vejledninger/vilkaar-for-data-anvendelse/"
            target="_blank"
            rel="noreferrer"
          >
            {words.terms}
          </a>
          ).
        </small>
      )}
    </section>
  );
}

/** A warning, so it stays in view. */
function LacksDaycares() {
  const installed = useRoads().state?.installed;
  return installed && !installed.all_daycares ? <small>{texts().home.fewDaycares}</small> : null;
}

/** The sums of all trips. */
function TravelTimes({ house, fields }: Omit<Props, "search">) {
  const times = [...fields.values()].filter(
    (field) => isTravelField(field) && !isDistance(field) && !house.not_applicable.includes(field.key),
  );
  if (times.length === 0) return null;
  return (
    <table className="lines">
      <tbody>
        {times.map((field) => (
          <tr key={field.key}>
            <th scope="row">
              {write(field.label)}
              {field.note.key !== "empty" && <Help of={write(field.label)}>{write(field.note)}</Help>}
            </th>
            <td>
              <FieldValue field={field} home={house} isInWords />
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

const nameOfKind = (field: Field | undefined) => (field ? upperFirst(placeOf(field)) : "");

function describeWay({ km, walk, bike }: NearPlace): string {
  const words = texts().home.neighbourhood;
  if (walk === null) return km === 0 ? words.liesInIt : words.straightLine;
  const byBike = bike === null ? "" : words.byBike(minutesOf(bike));
  return `${words.onFoot(minutesOf(walk))}${byBike}`;
}
