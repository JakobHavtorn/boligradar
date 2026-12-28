import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";

import type { AnswerPart, Exchange } from "./ask";
import { AskSection } from "./AskSection";
import type { NoteBook } from "./noteBook";
import { fakeApi, house, row, search } from "./test/fakeApi";

afterEach(() => {
  localStorage.clear();
});

const part = (changes: Partial<AnswerPart>): AnswerPart => ({
  text: "",
  quote: null,
  source: null,
  tool: "costs",
  doubts: [],
  numbers: [],
  ...changes,
});

const exchange = (changes: Partial<Exchange>): Exchange => ({
  question: "How old is the roof?",
  at: "2026-12-28T10:00:00Z",
  is_private_open: true,
  state: "done",
  problem: null,
  looked_up: [],
  parts: [],
  question_for_agent: null,
  model: "large",
  ...changes,
});

function show(answer: Exchange | null, isOn = true) {
  const { model, asking } = fakeApi([search()]);
  model.is_on = isOn;
  asking.exchange = answer;
  const addQuestion = vi.fn();
  const notes: NoteBook = {
    notes: { text: "", questions: [] },
    change: vi.fn(),
    addQuestion,
    error: null,
  };
  render(
    <QueryClientProvider client={new QueryClient()}>
      <AskSection search={1} house={house(row(1))} notes={notes} />
    </QueryClientProvider>,
  );
  return { user: userEvent.setup(), asking, addQuestion };
}

it("asks by keyboard, with the budget only while the switch is on", async () => {
  const { user, asking } = show(null);
  await user.type(await screen.findByRole("textbox", { name: "Your question" }), "Why?{Enter}");
  await user.click(screen.getByRole("checkbox", { name: /may see your budget/ }));
  await user.type(screen.getByRole("textbox", { name: "Your question" }), "Why not?{Enter}");
  expect(asking.asked).toEqual([
    { text: "Why?", is_private_open: true },
    { text: "Why not?", is_private_open: false },
  ]);
});

it("shows each part with what it rests on, and with what is in doubt", async () => {
  show(
    exchange({
      parts: [
        part({
          text: "It is from 2015.",
          quote: "Taget er fra 2015",
          source: "danbolig",
          tool: "listing_texts",
        }),
        part({ text: "It costs 700 kr.", doubts: ["unknown_number"], numbers: ["700"] }),
        part({
          text: "See [this](https://evil.example) <a href='x'>now</a>",
          tool: null,
          doubts: ["no_basis"],
        }),
      ],
    }),
  );
  expect((await screen.findByText("Taget er fra 2015")).tagName).toBe("Q");
  expect(screen.getByText(/does not know this number: 700/)).toBeTruthy();
  expect(screen.getByText(/does not say where this is from/)).toBeTruthy();
  // The answer cannot make a link. Those that show lead to parts of this page.
  expect(screen.getAllByRole("link").map((link) => link.getAttribute("href"))).toEqual([
    "#reading",
    "#costs",
  ]);
});

it("says what the model looks at, and can stop it", async () => {
  const { user } = show(exchange({ state: "answering", looked_up: ["costs", "home"] }));
  expect(await screen.findByText(/looks at: the costs, all fields/)).toBeTruthy();
  expect(screen.getByRole<HTMLButtonElement>("button", { name: "Ask" }).disabled).toBe(true);
  await user.click(screen.getByRole("button", { name: "Stop" }));
  expect(await screen.findByText("You stopped the answer.")).toBeTruthy();
});

it("adds a question that nobody can answer to the list for the agent", async () => {
  const { user, addQuestion } = show(exchange({ question_for_agent: "Hvor gammelt er taget?" }));
  await user.click(await screen.findByRole("button", { name: "Add to your questions" }));
  expect(addQuestion).toHaveBeenCalledWith("Hvor gammelt er taget?");
});

it("asks nothing while the model is off", async () => {
  show(null, false);
  expect(await screen.findByText(/The model is off/)).toBeTruthy();
  expect(screen.getByRole<HTMLInputElement>("textbox").disabled).toBe(true);
});
