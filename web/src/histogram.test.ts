import { expect, it } from "vitest";

import { histogramOf, medianOf } from "./histogram";

it("counts each value once, in bars with round borders", () => {
  const { low, high, width, counts } = histogramOf([31_200, 35_000, 35_100, 52_000], [58_900]);
  expect([low, high, width]).toEqual([30_000, 60_000, 5_000]);
  expect(counts).toEqual([1, 2, 0, 0, 1, 0]);
});

it("needs no range", () => {
  expect(histogramOf([500, 500])).toEqual({ low: 500, high: 501, width: 1, counts: [2] });
});

it("takes the middle of the two middle values", () => {
  expect(medianOf([9, 1, 5])).toBe(5);
  expect(medianOf([1, 9, 5, 6])).toBe(5.5);
});
