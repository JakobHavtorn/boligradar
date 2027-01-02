import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";

import type { Field } from "./api";
import { HomeFacts } from "./HomeFacts";
import { CATALOGUE, house, row, words } from "./test/fakeApi";

const [area] = CATALOGUE.fields;
const condition = (key: string, label: string, kind: Field["kind"], unit = ""): Field =>
  ({ ...area, key, label: words(label), kind, unit, group: "condition", options: [] }) as unknown as Field;
const FIELDS = new Map(
  [
    condition("bathroom_state", "State of the bathroom", "category"),
    condition("bathroom_year", "Bathroom renewed", "number", "year"),
  ].map((field) => [field.key, field]),
);

function show(notFitting: Record<string, string>) {
  const values = { bathroom_state: "Dated", bathroom_year: 2016 };
  const home = house(row(1, { values: { ...row(1).values, ...values } }), { not_fitting: notFitting });
  render(
    <QueryClientProvider client={new QueryClient()}>
      <HomeFacts house={home} fields={FIELDS} />
    </QueryClientProvider>,
  );
}

it("names the year of renewal beside a state from the photos that does not fit it", () => {
  show({ bathroom_state: "bathroom_year" });
  const state = screen.getByRole("rowheader", { name: /State of the bathroom/ }).closest("tr");
  expect(state?.textContent).toContain("Bathroom renewed: 2016. That does not fit the photos");
});

it("says nothing when the state fits the year", () => {
  show({});
  expect(screen.queryByText(/does not fit/)).toBeNull();
});
