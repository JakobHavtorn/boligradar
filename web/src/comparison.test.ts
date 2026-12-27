import { expect, it } from "vitest";

import { besideOthers, whyNotCompared } from "./comparison";
import { CATALOGUE, row } from "./test/fakeApi";

const similar = CATALOGUE.fields.find(
  (field) => field.key === "price_vs_similar",
) as (typeof CATALOGUE.fields)[0];
const postcode = { ...similar, key: "price_vs_postcode", compared_with: "postcode" } as const;
const home = (
  others: number,
  gap: "too_few" | "no_place" | null = null,
  home_type: "house" | "apartment" = "house",
) =>
  row(1, {
    home_type,
    comparisons: { price_vs_similar: { others, gap }, price_vs_postcode: { others, gap } },
  });

it("says how far a price is from the others, and how many there are", () => {
  expect(besideOthers(similar, home(14), -9)).toBe("9% below 14 similar homes nearby");
  expect(besideOthers(postcode, home(42), 4)).toBe("4% above 42 homes in 8000");
  expect(besideOthers(postcode, home(42, null, "apartment"), 0)).toBe("the same as 42 apartments in 8000");
});

it("says why there is no comparison", () => {
  expect(whyNotCompared(similar, home(3, "too_few"))).toBe("too few similar homes nearby to compare (3)");
  expect(whyNotCompared(postcode, home(3, "too_few"))).toBe("too few homes in 8000 to compare (3)");
  expect(whyNotCompared(similar, home(0, "no_place"))).toBe("we do not know where the home is");
  expect(whyNotCompared(similar, home(14))).toBeNull();
});
