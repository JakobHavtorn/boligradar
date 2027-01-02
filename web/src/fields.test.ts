import { expect, it } from "vitest";

import type { Field } from "./api";
import { fieldsFor } from "./fields";
import { search } from "./test/fakeApi";

const monthly = {
  key: "monthly_cost",
  label: { key: "field.monthly_cost", values: [] },
  needs: ["price", "heating"],
} as unknown as Field;

it("names the monthly cost by what the search counts", () => {
  const counting = search();
  const other = { ...counting, budget: { ...counting.budget, counts_heating: false } };
  expect(fieldsFor([monthly], counting).get("monthly_cost")).toBe(monthly);
  expect(fieldsFor([monthly], other).get("monthly_cost")).toMatchObject({
    label: { key: "raw", values: ["Monthly cost without heating"] },
    needs: ["price"],
  });
});
it("leaves out travel times while the search has no trips, unless a limit still uses one", () => {
  const weekly = {
    key: "weekly_travel",
    label: { key: "field.weekly_travel", values: [] },
  } as unknown as Field;
  const none = search();
  expect(fieldsFor([weekly], none).size).toBe(0);
  const limit = { field: "weekly_travel", op: "<=", value: 300, if_unknown: "flag" } as const;
  expect(fieldsFor([weekly], { ...none, must: [limit] }).size).toBe(1);
  const trip = { name: "To work", people: ["Ea"], stops: ["home", "work"], times_per_week: 5 };
  const trips = [{ ...trip, mode: "auto" as const, bike_max_km: null, arrive_by: "08:00" }];
  expect(fieldsFor([weekly], { ...none, travel: { ...none.travel, trips } }).size).toBe(1);
});
