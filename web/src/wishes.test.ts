import { describe, expect, it } from "vitest";

import type { Field, Wish } from "./api";
import { search } from "./test/fakeApi";
import { newWish, pointsAt, pointsLine, withWishes } from "./wishes";

const field = (changes: Partial<Field>): Field => ({
  key: "living_area",
  label: "Living area",
  kind: "number",
  group: "home",
  unit: "m²",
  low: 0,
  high: 400,
  step: 5,
  options: [],
  operators: ["<=", ">="],
  is_whole: false,
  compared_with: null,
  note: "",
  register_part: null,
  only_in_text: false,
  is_of_one_type: false,
  accuracy: [],
  is_uncertain: false,
  is_estimate: false,
  needs: [],
  ...changes,
});
const more: Wish = { ...newWish(field({})), ideal: 180, worst: 100 };
const range: Wish = { ...more, ideal: null, worst: null, good: [600, 1000] };

describe("points", () => {
  it("rise from the worst to the best value, in either direction", () => {
    expect([90, 100, 140, 180, 300].map((value) => pointsAt(more, value))).toEqual([0, 0, 0.5, 1, 1]);
    const less = { ...more, ideal: 100, worst: 180 };
    expect([90, 140, 300].map((value) => pointsAt(less, value))).toEqual([1, 0.5, 0]);
  });

  it("are full in a good range and fall to half and double", () => {
    expect([300, 450, 600, 1000, 1500, 2000].map((value) => pointsAt(range, value))).toEqual([
      0, 0.5, 1, 1, 0.5, 0,
    ]);
  });

  it("make a line with corners inside the chart only", () => {
    expect(pointsLine(range, 0, 1500)).toEqual([
      [0, 0],
      [300, 0],
      [600, 1],
      [1000, 1],
      [1500, 0.5],
    ]);
  });
});

describe("a new wish", () => {
  it("wants less of a cost or a distance, and more of the rest", () => {
    expect(newWish(field({}))).toMatchObject({ ideal: 300, worst: 100, weight: 3 });
    expect(newWish(field({ group: "costs" }))).toMatchObject({ ideal: 100, worst: 300 });
    expect(newWish(field({ group: "location" }))).toMatchObject({ ideal: 100, worst: 300 });
    expect(newWish(field({ low: 0, high: 2, step: 1 }))).toMatchObject({ ideal: 2, worst: 0 });
    expect(newWish(field({ kind: "yes_no" })).value).toBe(true);
  });
});

it("sorts by score from the first wish until the last one is gone", () => {
  const first = withWishes(search(), [more]);
  expect(first.sort).toEqual({ field: "score", descending: true });
  const chosen = { ...first, sort: { field: "living_area", descending: true } };
  expect(withWishes(chosen, [more, range]).sort.field).toBe("living_area");
  expect(withWishes(first, []).sort.field).toBe("price");
});

it("a good range below zero falls over its own width", () => {
  const below: Wish = { ...range, good: [-20, 0] };
  expect([-40, -30, -20, 0, 10, 20].map((value) => pointsAt(below, value))).toEqual([0, 0.5, 1, 1, 0.5, 0]);
});
