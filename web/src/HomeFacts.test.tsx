import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";

import type { Field, House } from "./api";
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

function show(conflicts: House["conflicts"]) {
  const values = { bathroom_state: "Dated", bathroom_year: 2016 };
  const home = house(row(1, { values: { ...row(1).values, ...values } }), { conflicts });
  render(
    <QueryClientProvider client={new QueryClient()}>
      <HomeFacts house={home} fields={FIELDS} />
    </QueryClientProvider>,
  );
}

/** The model states the conflict; code checks the evidence on each side and chooses none. */
it("shows each side of a fact whose sources disagree", () => {
  show([
    {
      key: "bathroom_state",
      label: words("State of the bathroom"),
      sides: [
        {
          value: "Dated",
          evidence: [
            {
              source: "danbolig",
              quote: "badeværelset er fra 1960",
              photo: null,
              caption: null,
              finding: null,
            },
          ],
        },
        {
          value: "New",
          evidence: [
            { source: null, quote: null, photo: "/api/photos/b.jpg", caption: "Bad", finding: null },
          ],
        },
      ],
    },
  ]);
  const conflict = screen.getByText(/State of the bathroom: The sources disagree:/).closest("p");
  if (!conflict) throw new Error("no conflict");
  expect(conflict.textContent).toContain("Dated");
  expect(conflict.textContent).toContain("danbolig says badeværelset er fra 1960");
  expect(conflict.textContent).toContain("New");
  expect(conflict.querySelector("img")?.getAttribute("src")).toBe("/api/photos/b.jpg");
});

it("says nothing when the sources agree", () => {
  show([]);
  expect(screen.queryByText(/sources disagree/)).toBeNull();
});
