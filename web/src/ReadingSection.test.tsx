import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";
import { words } from "./test/fakeApi";

import type { Field, House, ReadText } from "./api";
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
  ].map((field) => [field.key, field as unknown as Field]),
);

const text: ReadText = {
  listing_id: 1,
  source: "danbolig",
  text: "Haven er stor.",
  read: "2026-01-02T10:00:00+00:00",
  model: "small",
  is_old: true,
  facts: [
    {
      key: "bedrooms",
      label: words("Bedrooms"),
      value: 4,
      quote: "fire soveværelser",
      confidence: "high",
    },
    { key: "has_lift", label: words("Lift"), value: false, quote: "ingen elevator", confidence: "low" },
  ],
  not_stated: [words("Home office")],
  unverified: [words("Roof replaced")],
  changes: [
    { since: "2026-01-02T10:00:00+00:00", removed: ["Taget er fra 1960."], added: ["Haven er stor."] },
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
        house={{ ...home, reading: { ...home.reading, ...reading } }}
        fields={FIELDS}
        onLabel={vi.fn()}
      />
    </QueryClientProvider>,
  );
  return userEvent.setup();
}

it("shows each fact with the words that prove it", () => {
  show({ texts: [text] });
  const facts = within(screen.getByRole("table"));
  expect(facts.getByRole("row", { name: /Bedrooms\s*fire soveværelser\s*4/ })).toBeTruthy();
  expect(facts.getByRole("row", { name: /Lift\s*ingen elevator\s*No\s*The model is not sure/ })).toBeTruthy();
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
  show({ texts: [text], state: "reading", problem: words("The limit is reached.") });
  expect(screen.getByRole("button", { name: "Stop" })).toBeTruthy();
  expect(screen.getByRole("alert").textContent).toBe("The limit is reached.");
});

it("corrects a fact with the keyboard, and gives the focus back", async () => {
  const user = show({ texts: [text] });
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
  show({ texts: [{ ...text, text: "Der er fire soveværelser og en have." }] });
  expect(screen.getByText("fire soveværelser", { selector: "mark" })).toBeTruthy();
});

const photos: House["reading"]["photos"] = {
  offered: 31,
  shown: 12,
  looked: "2026-01-02T10:00:00+00:00",
  model: "small",
  seen: [
    {
      key: "has_lift",
      label: words("Lift"),
      value: true,
      confidence: "low",
      photo: "/api/photos/a.jpg",
      caption: "Trappe",
      counts: true,
      quote: null,
    },
    {
      key: "bedrooms",
      label: words("Bedrooms"),
      value: 4,
      confidence: "medium",
      photo: null,
      caption: null,
      counts: false,
      quote: null,
    },
  ],
  not_seen: [words("Daylight")],
  has_new: false,
};

it("shows each fact from a photo beside its photo, as less certain", () => {
  show({ photos });
  const [lift, bedrooms] = screen.getAllByRole("listitem");
  if (!lift || !bedrooms) throw new Error("a fact is missing");
  const picture = within(lift).getByRole("img", { name: "What shows lift: Trappe" });
  expect(picture.getAttribute("src")).toBe("/api/photos/a.jpg");
  expect(lift.textContent).toContain("The model is not sure");
  within(lift).getByRole("button", { name: "Correct Lift" });
  expect(bedrooms.textContent).toContain("The photo is gone");
  expect(bedrooms.textContent).toContain("Something better states this fact");
  screen.getByText(/^Less certain than the text/);
  screen.getByText(/by small, in 12 of 31 photos/);
  expect(screen.getByText("Not in the photos:").parentElement?.textContent).toContain("daylight");
});

it("offers to read a home that has only new photos", () => {
  show({ photos: { ...photos, has_new: true } });
  screen.getByRole("button", { name: "Read this home again" });
  screen.getByText(/There is more to see in the photos\. The model reads only what is new/);
});

it("always offers to read again, and says what is new or that nothing is", async () => {
  const user = show({ texts: [{ ...text, is_old: false }], photos });
  screen.getByText(/^Nothing is new since 2 Jan/);
  const again = screen.getByRole("button", { name: "Read this home again" });
  await waitFor(() => {
    expect(again).toHaveProperty("disabled", false);
  });
  await user.click(again);
  expect(screen.queryByRole("alert")).toBeNull();
  cleanup();
  show({ texts: [text], has_new_text: true });
  screen.getByText(/A text is new or has changed/);
  cleanup();
  show({ texts: [{ ...text, is_old: false }], has_new_text: true });
  screen.getByText(/Boligradar looks for more in the texts now/);
});

it("shows the words of the text that a fact from a photo also rests on", () => {
  const [lift, ...rest] = photos.seen;
  if (!lift) throw new Error("a fact is missing");
  show({ photos: { ...photos, seen: [{ ...lift, quote: "elevatoren er fra 2020" }, ...rest] } });
  const [shown] = screen.getAllByRole("listitem");
  expect(shown?.querySelector("q")?.textContent).toBe("elevatoren er fra 2020");
});
