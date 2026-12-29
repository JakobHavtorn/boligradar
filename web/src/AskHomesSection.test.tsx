import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";

import type { AnswerPart, Exchange } from "./ask";
import { AskHomesSection } from "./AskHomesSection";
import { usePicks } from "./picks";
import { fakeApi, search } from "./test/fakeApi";

afterEach(() => {
  localStorage.clear();
  sessionStorage.clear();
});

const seven = { id: 7, address: "Prøvevej 7, 8000 Aarhus C" };
const nine = { id: 9, address: "Prøvevej 9, 8000 Aarhus C" };

const part = (changes: Partial<AnswerPart>): AnswerPart => ({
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
  model: "large",
  is_old: false,
};

function Section({ onOpen }: { onOpen: (home: number) => void }) {
  return <AskHomesSection search={1} picks={usePicks(1)} onOpen={onOpen} />;
}

function show(isOn = true) {
  const { model, asking } = fakeApi([search()]);
  model.is_on = isOn;
  asking.exchanges = [ANSWER];
  const onOpen = vi.fn();
  render(
    <QueryClientProvider client={new QueryClient()}>
      <Section onOpen={onOpen} />
    </QueryClientProvider>,
  );
  return { user: userEvent.setup(), asking, onOpen };
}

it("links each part to its homes, and says how many homes state a fact", async () => {
  const { user, onOpen } = show();
  await user.click(await screen.findByText("Ask about these homes", { selector: "summary" }));
  expect(screen.getByText("Garden faces: known for 2 of 23 homes.")).toBeTruthy();
  expect(screen.getByText(/From the text of .* about Prøvevej 9/)).toBeTruthy();
  expect(screen.getByText(/named a home that it did not find/)).toBeTruthy();
  expect(screen.getAllByRole("link").map((link) => link.getAttribute("href"))).toEqual([
    "/searches/1/homes/7",
    "/searches/1/homes/9",
    "/searches/1/homes/7",
  ]);
  await user.click(screen.getByRole("link", { name: "Prøvevej 9" }));
  expect(onOpen).toHaveBeenCalledWith(9);
});

it("picks the homes of an answer to compare them", async () => {
  const { user } = show();
  await user.click(await screen.findByText("Ask about these homes", { selector: "summary" }));
  const homes = within(screen.getByRole("list", { name: "Homes in this answer" }));
  expect(homes.getAllByRole("listitem")).toHaveLength(2);
  await user.click(homes.getByRole("button", { name: "Pick Prøvevej 9 to compare" }));
  expect(localStorage.getItem("boligradar:picks:1")).toBe("9");
});

it("asks about the search", async () => {
  const { user, asking } = show();
  await user.click(await screen.findByText("Ask about these homes", { selector: "summary" }));
  await user.type(screen.getByRole("textbox", { name: "Your question" }), "Why?{Enter}");
  expect(asking.asked).toEqual([{ text: "Why?", is_private_open: true }]);
});
