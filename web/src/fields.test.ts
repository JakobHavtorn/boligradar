import { expect, it } from "vitest";

import type { Field } from "./api";
import { fieldsFor } from "./fields";
import { search } from "./test/fakeApi";

const monthly = { key: "monthly_cost", label: "Monthly cost", needs: ["price", "heating"] } as Field;

it("names the monthly cost by what the search counts", () => {
  const counting = search();
  const other = { ...counting, budget: { ...counting.budget, counts_heating: false } };
  expect(fieldsFor([monthly], counting).get("monthly_cost")).toBe(monthly);
  expect(fieldsFor([monthly], other).get("monthly_cost")).toMatchObject({
    label: "Monthly cost without heating",
    needs: ["price"],
  });
});
