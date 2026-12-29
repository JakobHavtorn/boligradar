import { expect, it } from "vitest";

import type { Field, House, TripOfHome } from "./api";
import { likeness, sectionsOf } from "./besideRows";
import { CATALOGUE, house, row } from "./test/fakeApi";

const weekly = { ...CATALOGUE.fields[0], key: "weekly_travel", label: "Weekly travel", unit: "min/week" };
const fields = new Map([...CATALOGUE.fields, weekly as Field].map((field) => [field.key, field]));

const trip = (mode: "bike" | "car", minutes: number): TripOfHome => ({
  name: "Out",
  people: ["Ea"],
  stops: ["home", "Office"],
  times_per_week: 5,
  chosen_mode: "auto",
  way: { mode, minutes, km: 5, ferry: false },
  other: null,
  weekly: minutes * 5,
});
const home = (id: number, changes: Partial<House>, weekly_travel: number | null): House =>
  house(row(id, { values: { weekly_travel, shop_distance: 0.8 } }), changes);

it("puts the trips and the nearest places of the homes beside each other", () => {
  const near = [{ field: "shop_distance", name: "Prøvekøb", km: 0.8, walk: 10, bike: 3, ferry: false }];
  const houses = [
    home(1, { near, travel: { trips: [trip("bike", 21)], chosen: [], spots: [] } }, 105),
    home(2, { near, travel: { trips: [trip("car", 12)], chosen: [], spots: [] } }, 60),
    home(3, { reasons: { weekly_travel: "there is no route for Out" } }, null),
  ];
  const section = sectionsOf(houses, fields).find(({ title }) => title === "Places and trips");
  const rows = new Map(section?.rows.map((one) => [one.label, one]));
  expect([...rows.keys()]).toEqual(["Weekly travel", "Out", "Supermarket", "Park"]);
  expect(rows.get("Out")?.cells.map(({ state, value }) => value ?? state)).toEqual([
    "21 min by bike",
    "12 min by car",
    "unknown",
  ]);
  const shops = rows.get("Supermarket");
  expect(shops && likeness(shops)).toBe("equal");
  const all = sectionsOf(houses, fields).find(({ title }) => title === "All values");
  expect(all?.rows.map(({ label }) => label)).not.toContain("Distance to supermarket");
});
