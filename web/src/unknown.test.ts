import { expect, it } from "vitest";

import type { Field } from "./api";
import { row } from "./test/fakeApi";
import { whyUnknown } from "./unknown";

const field = (key: string, label: string, needs: string[] = []) =>
  ({ key, label, needs }) as unknown as Field;
const plot = field("plot_size", "Plot");
const ownerCost = field("owner_cost", "Owner cost (ejerudgift)");
const monthly = field("monthly_cost", "Monthly cost", ["price", "owner_cost"]);
const rating = field("own_rating", "Our own rating");
const fields = new Map([plot, ownerCost, monthly, rating].map((one) => [one.key, one]));

it.each([
  [plot, false, "not read yet"],
  [plot, true, "not found"],
  [monthly, false, "needs owner cost (ejerudgift), not read yet"],
  [monthly, true, "needs owner cost (ejerudgift), not found"],
  [rating, false, "not rated"],
])("says why a value is unknown", (one, is_read, why) => {
  expect(whyUnknown(one, row(1, { is_read, values: { price: 3_000_000 } }), fields)).toBe(why);
});
