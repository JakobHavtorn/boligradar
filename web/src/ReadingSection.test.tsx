import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it } from "vitest";

import type { House, ReadText } from "./api";
import { ReadingSection } from "./ReadingSection";
import { fakeApi, house, row, search } from "./test/fakeApi";

const text: ReadText = {
  listing_id: 1,
  source: "danbolig",
  text: "Haven er stor.",
  read: "2026-01-02T10:00:00+00:00",
  model: "small",
  is_old: true,
  facts: [
    { key: "bedrooms", label: "Bedrooms", value: 4, quote: "fire soveværelser", confidence: "high" },
    { key: "lift", label: "Lift", value: false, quote: "ingen elevator", confidence: "low" },
  ],
  parking: [
    {
      is_garage: true,
      facts: [
        { key: "kind", label: "Seen in", value: "closed", quote: "en garage", confidence: "high" },
        {
          key: "placement",
          label: "Place",
          value: "integrated",
          quote: "integreret garage",
          confidence: "high",
        },
      ],
    },
  ],
  not_stated: ["Home office"],
  unverified: ["Roof replaced"],
  changes: [
    { since: "2026-01-02T10:00:00+00:00", removed: ["Taget er fra 1960."], added: ["Haven er stor."] },
  ],
};

function show(reading: Partial<House["reading"]>, isOn = true) {
  const { model } = fakeApi([search()]);
  model.is_on = isOn;
  const home = house(row(1));
  render(
    <QueryClientProvider client={new QueryClient()}>
      <ReadingSection house={{ ...home, reading: { ...home.reading, ...reading } }} />
    </QueryClientProvider>,
  );
  return userEvent.setup();
}

it("shows each fact with the words that prove it", () => {
  show({ texts: [text] });
  const facts = within(screen.getByRole("table"));
  expect(facts.getByRole("row", { name: /Bedrooms\s*fire soveværelser\s*4/ })).toBeTruthy();
  expect(facts.getByRole("row", { name: /Lift\s*ingen elevator\s*No\s*The model is not sure/ })).toBeTruthy();
  expect(
    facts.getByRole("row", { name: /Garage, place\s*integreret garage\s*inside the house/ }),
  ).toBeTruthy();
  expect(screen.getByText(/home office\./)).toBeTruthy();
  expect(screen.getByText(/roof replaced\./)).toBeTruthy();
  expect(screen.getByText(/The text has changed since/)).toBeTruthy();
  expect(screen.getByText("Taget er fra 1960.").tagName).toBe("DEL");
});

it("reads a home only when the model is on", async () => {
  show({ texts: [{ ...text, read: null }], has_new_text: true }, false);
  expect(await screen.findByText(/The model is off/)).toBeTruthy();
  expect(screen.getByRole("button", { name: "Read this home" })).toHaveProperty("disabled", true);
});

it("says that there is no text, and offers nothing", () => {
  show({});
  expect(screen.getByText(/No listing of this home has a text/)).toBeTruthy();
  expect(screen.queryByRole("button")).toBeNull();
});

it("can stop, and says why a reading failed", () => {
  show({ texts: [text], state: "reading", problem: "The limit is reached." });
  expect(screen.getByRole("button", { name: "Stop" })).toBeTruthy();
  expect(screen.getByRole("alert").textContent).toBe("The limit is reached.");
});
