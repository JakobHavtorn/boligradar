import { useMemo, useState } from "react";

import type { Field, House, NearPlace } from "./api";
import { FieldValue } from "./FieldValue";
import { formatDate, formatNumber } from "./format";
import { Help } from "./Help";
import { HomeMap } from "./map/HomeMap";
import type { Fit } from "./map/MapCanvas";
import { FEW_DAYCARES, useRoads } from "./roads";
import { isDistance, isTravelField, minutesOf, placeOf } from "./travel";
import { TripSection } from "./TripSection";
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
              The nearest places
              <Help of="the nearest places">
                From OpenStreetMap, which volunteers make. So a place can be missing or closed. A school near
                the home is not always the school of its district.
              </Help>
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
                            title={shown === key ? "Show the home" : "Show it on the map"}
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
                            {formatNumber(place.km)} km<span className="quiet">, {describeWay(place)}</span>
                            {place.ferry && <small>With a ferry. The wait is not counted.</small>}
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
            <small>© OpenStreetMap contributors</small>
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
  return (
    <section aria-labelledby="school-district">
      <h3 id="school-district">
        School district
        <Help of="the school district">
          The municipality decides the districts, and they can change. A child has a right to a place at the
          school of its district. Private schools have no district.
        </Help>
      </h3>
      {!answer || !districts ? (
        <p className="unknown">Not checked.</p>
      ) : districts.length === 0 ? (
        <p>The home is in no school district in the register of the municipality.</p>
      ) : (
        <ul>
          {districts.map(({ school, first_grade, last_grade }) => (
            <li key={`${school} ${first_grade}`}>
              <b>{school}</b> <span className="quiet">{describeGrades(first_grade, last_grade)}</span>
            </li>
          ))}
        </ul>
      )}
      {answer && (
        <small>
          Read {formatDate(answer.looked_up)}. {answer.credit} (
          <a
            href="https://www.geodanmark.dk/home/vejledninger/vilkaar-for-data-anvendelse/"
            target="_blank"
            rel="noreferrer"
          >
            terms
          </a>
          ).
        </small>
      )}
    </section>
  );
}

function describeGrades(first: string, last: string): string {
  return first === last ? first : `${first} to ${last}`;
}

/** A warning, so it stays in view. */
function LacksDaycares() {
  const installed = useRoads().state?.installed;
  return installed && !installed.all_daycares ? <small>{FEW_DAYCARES}</small> : null;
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
              {field.label}
              {field.note && <Help of={field.label}>{field.note}</Help>}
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
  if (walk === null) return km === 0 ? "the home lies in it" : "in a straight line";
  const byBike = bike === null ? "" : `, ${minutesOf(bike)} by bike`;
  return `${minutesOf(walk)} on foot${byBike}`;
}
