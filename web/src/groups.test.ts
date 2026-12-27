import { expect, it } from "vitest";

import { countText, groupName } from "./groups";
import { CATALOGUE, group } from "./test/fakeApi";

const fieldOf = (key: string) => CATALOGUE.fields.find((field) => field.key === key);
const area = fieldOf("living_area");
const rooms = { ...(area as NonNullable<typeof area>), unit: "", is_whole: true };

it("names a range without a doubt about its ends", () => {
  expect(groupName(group("0", { high: 100 }), area)).toBe("Under 100 m²");
  expect(groupName(group("1", { low: 100, high: 150 }), area)).toBe("100 m² to under 150 m²");
  expect(groupName(group("2", { low: 150 }), area)).toBe("150 m² or more");
  expect(groupName(group("1", { low: 3, high: 4 }), rooms)).toBe("3");
  expect(groupName(group("1", { low: 3, high: 6 }), rooms)).toBe("3 to 5");
});

it("names the homes that have no value", () => {
  expect(groupName(group("unknown", { membership: "unknown" }), area)).toBe("Not known");
  expect(groupName(group("unknown", { membership: "unknown" }), undefined)).toBe("Place not known");
  expect(groupName(group("not_applicable", { membership: "not_applicable" }), area)).toBe("Does not apply");
  expect(groupName(group("0", { value: false }), rooms)).toBe("No");
});

it("counts the homes that fit", () => {
  expect(countText(group("0", { count: 26, considered: 42 }), "matches")).toBe("26 of 42 homes fit");
  expect(countText(group("0", { count: 1, considered: 1 }), "matches")).toBe("1 of 1 home fits");
  expect(countText(group("0", { count: 3, considered: 9 }), "hidden")).toBe("3 of 9 homes hidden");
});
