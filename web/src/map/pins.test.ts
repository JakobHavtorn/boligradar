import { expect, it } from "vitest";

import { byAddress, homeFeatures, pinOf, startBounds, type Placed } from "./pins";

const place = (id: number, point: [number, number], changes: Partial<Placed> = {}): Placed => ({
  id,
  street: `Prøvevej ${id}`,
  postcode: "8000",
  city: "Aarhus C",
  score: null,
  perhaps_gone: false,
  point,
  ...changes,
});

it("puts the apartments of a building in the order of floor and door", () => {
  const streets = ["Prøvevej 1, 10. tv", "Prøvevej 1, 2. th", "Prøvevej 1, st. tv", "Prøvevej 1, 2. mf"];
  const places = streets.map((street, id) => place(id, [10, 56], { street }));
  expect(places.sort(byAddress).map(({ street }) => street.slice(12))).toEqual([
    "st. tv",
    "2. mf",
    "2. th",
    "10. tv",
  ]);
});

it("gives a home without a score another look than one with a low score", () => {
  expect(pinOf({ score: { points: 0, best: 10 } })).toBe("pin 0");
  // Nothing is known about any wish.
  expect(pinOf({ score: { points: null, best: 100 } })).toBe("pin ? dashed");
  // The search has no wishes.
  expect(pinOf({ score: null })).toBe("pin dot");
});

it("marks a home where much is unknown", () => {
  expect(pinOf({ score: { points: 41.6, best: 70 } })).toBe("pin 42");
  expect(pinOf({ score: { points: 41.6, best: 80 } })).toBe("pin 42 dashed");
});

it("sends only the look of a home to the map library", () => {
  const [feature] = homeFeatures([place(7, [10, 56])]).features;
  expect(feature?.properties).toEqual({ id: 7, pin: "pin dot" });
});

it("starts with the regions, then the homes, then the country", () => {
  const ring: [number, number][] = [
    [9, 55],
    [10, 55],
    [10, 57],
    [9, 55],
  ];
  const homes = [place(1, [11, 56]), place(2, [12, 55.5])];
  expect(startBounds([{ name: "A", borders: [[ring]], missing: [] }], homes)).toEqual([9, 55, 10, 57]);
  expect(startBounds([{ name: "A", borders: [], missing: ["8000"] }], homes)).toEqual([11, 55.5, 12, 56]);
  expect(startBounds([], [])).toEqual([8, 54.5, 12.8, 57.8]);
});

it("puts a star on a favourite, with or without a score", () => {
  expect(pinOf({ score: { points: 41.6, best: 80 }, isFavourite: true })).toBe("pin 42 dashed star");
  expect(pinOf({ score: null, isFavourite: true })).toBe("pin dot star");
});

it("marks a home that is perhaps no longer for sale with a pale pin", () => {
  expect(pinOf({ score: { points: 41.6, best: 80 }, perhaps_gone: true })).toBe("pin 42 dashed perhaps");
  expect(pinOf({ score: null, perhaps_gone: true })).toBe("pin dot perhaps");
  expect(pinOf({ score: { points: 41.6, best: 80 }, isFavourite: true, perhaps_gone: true })).toBe(
    "pin 42 dashed star perhaps",
  );
});
