import { expect, it } from "vitest";

import { parseRoute, pathOf, type Route } from "./route";

it.each<Route>([
  { view: "start" },
  { view: "list", search: 1, groupBy: null, only: null },
  { view: "list", search: 1, groupBy: { by: "region", borders: [] }, only: "unknown" },
  { view: "list", search: 1, homes: [3, 7] },
  { view: "edit", search: 1 },
  { view: "home", search: 1, home: 7 },
  { view: "label", search: 1, home: 7 },
  { view: "groups", search: 1, groupBy: null },
  { view: "groups", search: 1, groupBy: { by: "price_vs_similar", borders: [-10, 0, 10] } },
  { view: "homes", search: 1, homes: [3, 7] },
])("comes back to the same place from the address", (route) => {
  expect(parseRoute(pathOf(route))).toEqual(route);
});

it("takes each home once, and leaves out what is no number", () => {
  expect(parseRoute("/searches/1/compare?homes=3,x,3,7")).toEqual({
    view: "homes",
    search: 1,
    homes: [3, 7],
  });
});
