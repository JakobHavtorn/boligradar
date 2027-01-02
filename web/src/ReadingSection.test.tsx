import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";
import { words } from "./test/fakeApi";

import type { Evidence, Field, House } from "./api";
import { ReadingSection } from "./ReadingSection";
import { fakeApi, house, row, search } from "./test/fakeApi";

const FIELDS = new Map(
  [
    {
      key: "bedrooms",
      label: { key: "raw", values: ["Bedrooms"] },
      kind: "number",
      unit: "",
      options: [],
    },
    {
      key: "has_lift",
      label: { key: "raw", values: ["Lift"] },
      kind: "yes_no",
      unit: "",
      options: [],
    },
    {
      key: "kitchen_state",
      label: { key: "raw", values: ["State of the kitchen"] },
      kind: "category",
      unit: "",
      options: [],
    },
  ].map((field) => [field.key, field as unknown as Field]),
);

const said = (source: string, quote: string): Evidence => ({
  source,
  quote,
  photo: null,
  caption: null,
  finding: null,
});
const seen = (photo: string | null, caption: string | null): Evidence => ({
  source: null,
  quote: null,
  photo,
  caption,
  finding: null,
});

const READING: House["reading"] = {
  state: "idle",
  problem: null,
  read: "2026-01-02T10:00:00+00:00",
  model: "small",
  is_old: false,
  news: [],
  photos_shown: 12,
  photos_offered: 31,
  photos_missed: 2,
  facts: [
    {
      key: "bedrooms",
      label: words("Bedrooms"),
      value: 4,
      confidence: "high",
      evidence: [said("danbolig", "fire soveværelser")],
    },
    {
      key: "has_lift",
      label: words("Lift"),
      value: false,
      confidence: "low",
      evidence: [said("danbolig", "ingen elevator")],
    },
  ],
  not_stated: [words("Home office")],
  unverified: [words("Roof replaced")],
  conflicts: [],
  questions: [],
  corrections: [],
  texts: [
    {
      id: "text:danbolig",
      source: "danbolig",
      text: "Haven er stor.",
      changes: [
        { since: "2026-01-02T10:00:00+00:00", removed: ["Taget er fra 1960."], added: ["Haven er stor."] },
      ],
    },
  ],
};

let corrected: unknown[] = [];

function show(reading: Partial<House["reading"]>, isOn = true) {
  const { model, corrections } = fakeApi([search()]);
  corrected = corrections;
  model.is_on = isOn;
  const home = house(row(1));
  render(
    <QueryClientProvider client={new QueryClient()}>
      <ReadingSection
        house={{ ...home, reading: { ...home.reading, ...READING, ...reading } }}
        fields={FIELDS}
        onLabel={vi.fn()}
      />
    </QueryClientProvider>,
  );
  return userEvent.setup();
}

it("shows each fact with the words that prove it", () => {
  show({});
  const facts = within(screen.getByRole("table"));
  expect(facts.getByRole("row", { name: /Bedrooms\s*danbolig says.*4/ })).toBeTruthy();
  expect(facts.getByRole("row", { name: /Lift\s*danbolig says.*No\s*The model is not sure/ })).toBeTruthy();
  expect(screen.getByText(/home office\./)).toBeTruthy();
  expect(screen.getByText(/roof replaced\./)).toBeTruthy();
  expect(screen.getByText(/The agent has changed the text since/)).toBeTruthy();
  expect(screen.getByText("Taget er fra 1960.").tagName).toBe("DEL");
});

it("shows how many photos the model got, and that missing photos say nothing", () => {
  show({});
  expect(screen.getByText(/The model got 12 of 31 photos/)).toBeTruthy();
  expect(screen.getByText(/2 of the photos could not be got/)).toBeTruthy();
});

it("shows a fact that a photo proves, beside its picture", () => {
  show({
    facts: [
      ...READING.facts,
      {
        key: "kitchen_state",
        label: words("State of the kitchen"),
        value: "Good",
        confidence: "medium",
        evidence: [seen("/api/photos/a.jpg", "Køkken")],
      },
    ],
  });
  const picture = screen.getByRole("img", { name: "A photo shows it" });
  expect(picture.getAttribute("src")).toBe("/api/photos/a.jpg");
});

it("says that a photo is gone, when the file is", () => {
  show({
    facts: [
      {
        key: "kitchen_state",
        label: words("State of the kitchen"),
        value: "Good",
        confidence: "medium",
        evidence: [seen(null, "Køkken")],
      },
    ],
  });
  expect(screen.getByText("The photo is gone")).toBeTruthy();
});

it("shows each side of a conflict, and chooses none", () => {
  show({
    conflicts: [
      {
        key: "kitchen_state",
        label: words("State of the kitchen"),
        sides: [
          { value: "New", evidence: [said("danbolig", "køkkenet er fra 2021")] },
          { value: "Dated", evidence: [seen("/api/photos/a.jpg", "Køkken")] },
        ],
      },
    ],
  });
  const conflict = screen.getByText(/State of the kitchen: The sources disagree:/).closest("p");
  if (!conflict) throw new Error("no conflict");
  expect(conflict.textContent).toContain("New");
  expect(conflict.textContent).toContain("danbolig says køkkenet er fra 2021");
  expect(conflict.textContent).toContain("Dated");
});

it("reads a home only when the model is on", async () => {
  show({ read: null, texts: [], news: ["texts"] }, false);
  expect(await screen.findByText(/The model is off/)).toBeTruthy();
  expect(screen.getByRole("button", { name: "Read this home" })).toHaveProperty("disabled", true);
});

it("says that there is nothing to read, and offers nothing", () => {
  show({ read: null, texts: [], facts: [], not_stated: [], unverified: [], photos_offered: 0 });
  expect(screen.getByText(/has no text and no photos/)).toBeTruthy();
  expect(screen.queryByRole("button")).toBeNull();
});

it("can stop, and says why a reading failed", () => {
  show({ state: "reading", problem: words("The limit is reached.") });
  expect(screen.getByRole("button", { name: "Stop" })).toBeTruthy();
  expect(screen.getByRole("alert").textContent).toBe("The limit is reached.");
});

it("corrects a fact with the keyboard, and gives the focus back", async () => {
  const user = show({});
  const button = screen.getByRole("button", { name: "Correct Bedrooms" });
  button.focus();
  await user.keyboard("{Enter}");
  await user.keyboard("3{Enter}");
  expect(corrected).toEqual([["bedrooms", { value: 3 }]]);
  expect(document.activeElement).toBe(button);
  await user.click(screen.getByRole("button", { name: "Correct Lift" }));
  await user.click(screen.getByRole("button", { name: "Not true, and I do not know" }));
  expect(corrected.at(-1)).toEqual(["has_lift", { value: null }]);
});

it("marks the quotes in the text", () => {
  const [first] = READING.texts;
  if (!first) throw new Error("the home has no text");
  show({ texts: [{ ...first, text: "Der er fire soveværelser og en have." }] });
  expect(screen.getByText("fire soveværelser", { selector: "mark" })).toBeTruthy();
});

it("always offers to read again, and says what is new or that nothing is", async () => {
  const user = show({});
  screen.getByText(/^Nothing is new since 2 Jan/);
  const again = screen.getByRole("button", { name: "Read this home again" });
  await waitFor(() => {
    expect(again).toHaveProperty("disabled", false);
  });
  await user.click(again);
  expect(screen.queryByRole("alert")).toBeNull();
  cleanup();
  show({ news: ["texts", "photos"] });
  screen.getByText(/a text is new or has changed, and new photos/);
  cleanup();
  show({ news: ["findings", "questions"] });
  screen.getByText(/a report has new findings, and the household asks a new question/);
});
