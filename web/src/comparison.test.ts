import { expect, it } from "vitest";

import { besideOthers } from "./comparison";
import { CATALOGUE, row } from "./test/fakeApi";

const similar = CATALOGUE.fields.find(
  (field) => field.key === "price_vs_similar",
) as (typeof CATALOGUE.fields)[0];
const postcode = { ...similar, key: "price_vs_postcode", compared_with: "postcode" } as const;
const home = (others: number, home_type: "house" | "apartment" = "house") =>
  row(1, {
    home_type,
    comparisons: { price_vs_similar: { others }, price_vs_postcode: { others } },
  });

it("says how far a price is from the others, and how many there are", () => {
  expect(besideOthers(similar, home(14), -9)).toBe("9% below 14 similar homes nearby");
  expect(besideOthers(postcode, home(42), 4)).toBe("4% above 42 homes in 8000");
  expect(besideOthers(postcode, home(42, "apartment"), 0)).toBe("the same as 42 apartments in 8000");
});
