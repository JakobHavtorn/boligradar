import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";

import type { Field } from "./api";
import type { AnswerPart, Exchange } from "./ask";
import { openChat } from "./chats";
import { SearchConversation } from "./SearchConversation";
import { fakeApi, search } from "./test/fakeApi";

afterEach(() => {
  localStorage.clear();
  sessionStorage.clear();
});

const seven = { id: 7, address: "Prøvevej 7, 8000 Aarhus C", search: null };
const nine = { id: 9, address: "Prøvevej 9, 8000 Aarhus C", search: null };

const part = (changes: Partial<AnswerPart>): AnswerPart => ({
  form: "paragraph",
  text: "",
  quote: null,
  source: null,
  tool: "find_homes",
  doubts: [],
  numbers: [],
  fact: null,
  photo: null,
  homes: [],
  quoted_home: null,
  table: null,
  comparison: null,
  ...changes,
});

const ANSWER: Exchange = {
  question: "Which have the best garden?",
  at: "2026-12-28T10:00:00Z",
  is_private_open: true,
  state: "done",
  problem: null,
  looked_up: ["find_homes"],
  parts: [
    part({
      text: "Two are good.",
      homes: [seven, nine],
      quote: "en gynge",
      source: "danbolig",
      quoted_home: 9,
    }),
    part({ text: "One more.", homes: [seven], doubts: ["no_such_home"] }),
  ],
  remarks: ["Garden faces: known for 2 of 23 homes."],
  question_for_agent: null,
  follow_ups: [],
  model: "large",
  is_old: false,
};

const FIELDS = new Map(
  [
    { key: "plot_size", label: { key: "raw", values: ["Plot"] }, kind: "number", unit: "m²" },
    {
      key: "roof_year",
      label: { key: "raw", values: ["Roof replaced"] },
      kind: "number",
      unit: "year",
    },
  ].map((field) => [field.key, field as unknown as Field]),
);

function show(answer = ANSWER) {
  const { model, asking } = fakeApi([search()]);
  model.is_on = true;
  asking.exchanges = [answer];
  const onOpen = vi.fn();
  const onShowHomes = vi.fn();
  openChat({ search: 1, home: null });
  render(
    <QueryClientProvider client={new QueryClient()}>
      <SearchConversation
        search={1}
        name="Test search"
        fields={FIELDS}
        onOpen={onOpen}
        onShowHomes={onShowHomes}
        onModel={vi.fn()}
      />
    </QueryClientProvider>,
  );
  return { user: userEvent.setup(), asking, onOpen, onShowHomes };
}

it("links each part to its homes, and says how many homes state a fact", async () => {
  const { user, onOpen } = show();
  expect(await screen.findByText("Garden faces: known for 2 of 23 homes.")).toBeTruthy();
  await user.click(screen.getByRole("button", { name: "Source: Listing" }));
  expect(screen.getByText(/The text of .* about Prøvevej 9/)).toBeTruthy();
  expect(screen.getByRole("note").textContent).toMatch(/named a home that it did not find/);
  expect(screen.getAllByRole("link").map((link) => link.getAttribute("href"))).toEqual([
    "/searches/1/homes/7",
    "/searches/1/homes/9",
    "/searches/1/homes/7",
  ]);
  await user.click(screen.getByRole("link", { name: "Prøvevej 9" }));
  expect(onOpen).toHaveBeenCalledWith(9, undefined, 1);
});

it("picks the homes of an answer to compare them", async () => {
  const { user, onShowHomes } = show();
  const homes = within(await screen.findByRole("list", { name: "Homes in this answer" }));
  expect(homes.getAllByRole("listitem")).toHaveLength(2);
  await user.click(homes.getByRole("button", { name: "Pick Prøvevej 9 to compare" }));
  expect(localStorage.getItem("boligradar:picks:1")).toBe("9");
  await user.click(screen.getByRole("button", { name: "Show these homes on the map" }));
  expect(onShowHomes.mock.lastCall?.[0]).toHaveLength(2);
});

it("asks about the search", async () => {
  const { user, asking } = show();
  await user.type(screen.getByRole("textbox", { name: "Your question" }), "Why?{Enter}");
  expect(asking.asked).toEqual([{ text: "Why?", is_private_open: true }]);
});

it("links a home where the text names it, and shows a table with what is unknown", async () => {
  const table = {
    fields: ["score_of_100", "plot_size", "roof_year"],
    rows: [
      { home: nine, values: [89, 1200, null] },
      { home: seven, values: [67, "does not apply", 2015] },
    ],
  };
  show({
    ...ANSWER,
    parts: [part({ text: "Prøvevej 9 is best, not Prøvevej 99.", homes: [nine] }), part({ table })],
  });
  const text = await screen.findByText(/is best, not Prøvevej 99/);
  expect(within(text).getAllByRole("link")).toHaveLength(1);
  const rows = within(screen.getByRole("region", { name: "Table of homes" })).getAllByRole("row");
  expect(rows.map((row) => [...row.children].map((cell) => cell.textContent))).toEqual([
    ["Home", "Score", "Plot", "Roof replaced"],
    ["Prøvevej 9", "89", "1.200 m²", "?unknown"],
    ["Prøvevej 7", "67", "–does not apply", "2015"],
  ]);
});
