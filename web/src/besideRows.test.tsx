import { expect, it } from "vitest";

import type { Field, House, TripOfHome } from "./api";
import { likeness, sectionsOf } from "./besideRows";
import { CATALOGUE, house, row, words } from "./test/fakeApi";

const weekly = {
  ...CATALOGUE.fields[0],
  key: "weekly_travel",
  label: words("Weekly travel"),
  unit: "min/week",
};
const fields = new Map([...CATALOGUE.fields, weekly as unknown as Field].map((field) => [field.key, field]));

const trip = (mode: "bike" | "car", minutes: number): TripOfHome => ({
  name: "Out",
  people: ["Ea"],
  stops: ["home", "Office"],
  times_per_week: 5,
  chosen_mode: "auto",
  arrive_by: "08:00:00",
  way: { mode, minutes, km: 5, ferry: false, leaves: null, walk_only: false },
  other: null,
  weekly: minutes * 5,
});
const home = (id: number, changes: Partial<House>, weekly_travel: number | null): House =>
  house(row(id, { values: { weekly_travel, shop_distance: 0.8 } }), changes);

it("puts the trips and the nearest places of the homes beside each other", () => {
  const near = [
    { field: "shop_distance", name: "Prøvekøb", km: 0.8, walk: 10, bike: 3, ferry: false, point: null },
  ];
  const houses = [
    home(1, { near, travel: { trips: [trip("bike", 21)], chosen: [], spots: [] } }, 105),
    home(2, { near, travel: { trips: [trip("car", 12)], chosen: [], spots: [] } }, 60),
    home(3, { reasons: { weekly_travel: words("there is no route for Out") } }, null),
  ];
  const section = sectionsOf(houses, fields).find(({ title }) => title === "Neighbourhood");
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

it("says beside each other why a cost that is in no listing is unknown", () => {
  const plot = home(1, {}, null);
  const part = {
    label: words("The house to build"),
    amount: null,
    needs: null,
    is_estimate: false,
  };
  plot.costs = { ...plot.costs, monthly: [{ ...part, why_unknown: words("no house yet") }] };
  const costs = sectionsOf([plot, home(2, {}, null)], fields).flatMap(({ rows }) => rows);
  const cells = costs.find(({ label }) => label === "The house to build")?.cells;
  expect(cells?.[0]).toMatchObject({ state: "unknown", content: { props: { children: "no house yet" } } });
  expect(cells?.[1]?.state).toBe("not_applicable");
});
