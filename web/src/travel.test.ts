import { describe, expect, it } from "vitest";

import type { StopPlace, Travel, Trip } from "./api";
import { search } from "./test/fakeApi";
import { canBeCalled, canLeaveOut, changePlace, newTrip, removePlace, stopsFor, wayBack } from "./travel";

const place = (name: string): StopPlace => ({
  name,
  address: "",
  point: [10, 56],
  kind: null,
  on_the_way: false,
  in_district: false,
});
const trip = (name: string, ...stops: string[]): Trip => ({
  name,
  people: ["Ea"],
  stops,
  times_per_week: 5,
  mode: "auto",
  bike_max_km: null,
  arrive_by: "08:00",
});
const travel: Travel = {
  ...search().travel,
  places: [place("Work"), place("Club")],
  trips: [trip("Out", "home", "Club", "Work"), trip("Sport", "home", "Club")],
};

describe("places and trips", () => {
  it("lets the trips follow the new name of a place", () => {
    const changed = changePlace(travel, 0, place("Office"));
    expect(changed.trips[0]?.stops).toEqual(["home", "Club", "Office"]);
    expect(changed.places[0]?.name).toBe("Office");
  });

  it("removes a place with the trips that stop there, and no others", () => {
    expect(removePlace(travel, "Work").trips.map(({ name }) => name)).toEqual(["Sport"]);
    expect(removePlace(travel, "Club").trips).toEqual([]);
  });

  it("starts with a place that no trip uses", () => {
    const more = { ...travel, places: [...travel.places, place("School")] };
    expect(newTrip(more, ["Ea", "Bo"])).toMatchObject({ stops: ["home", "School"], people: ["Ea"] });
    expect(newTrip(more, [])).toBeNull();
    expect(newTrip(search().travel, ["Ea"])).toBeNull();
  });

  it("turns a trip around, with a name of its own", () => {
    const out = travel.trips[0] ?? trip("");
    const back = wayBack(travel, out);
    expect(back).toMatchObject({ name: "Out, back", stops: ["Work", "Club", "home"] });
    expect(wayBack({ ...travel, trips: [out, back] }, out).name).toBe("Out, back 2");
  });

  it("never stops twice in a row at the same place", () => {
    expect(stopsFor(travel, ["home", "Club", "Work"], 1)).toEqual(["Club"]);
    expect(canLeaveOut(["home", "Club", "home"], 1)).toBe(false);
    expect(canLeaveOut(["home", "Club", "home"], 2)).toBe(true);
    expect(canLeaveOut(["home", "Club"], 1)).toBe(false);
  });

  it("gives each place a name of its own, and not that of the home", () => {
    expect(canBeCalled(travel.places, "work")).toBe(false);
    expect(canBeCalled(travel.places, "work", 0)).toBe(true);
    expect(canBeCalled(travel.places, "Home")).toBe(false);
  });
});
