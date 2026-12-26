import { expect, it } from "vitest";

import { formatValue, parseNumber } from "./format";

it.each([
  ["3000000", 3_000_000],
  ["3.000.000", 3_000_000],
  ["3 000 000", 3_000_000],
  ["4,5", 4.5],
  ["4.5", 4.5],
  ["1.250,5", 1250.5],
  ["", null],
  ["abc", null],
  ["1.2.3", null],
])("reads %s", (text, value) => {
  expect(parseNumber(text)).toBe(value);
});

it("reads one point as a decimal point where decimals are normal", () => {
  expect(parseNumber("4.125", true)).toBe(4.125);
  expect(parseNumber("4.125")).toBe(4125);
});

it("shows a year without separators or a unit", () => {
  expect(formatValue({ unit: "year" }, 1972)).toBe("1972");
  expect(formatValue({ unit: "m²" }, 1972)).toBe("1.972 m²");
  expect(formatValue({ unit: "" }, true)).toBe("Yes");
});
