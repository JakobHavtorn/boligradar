import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";

import type { Field } from "./api";
import type { AnswerPart, Exchange } from "./ask";
import { openChat } from "./chats";
import { HomeConversation } from "./HomeConversation";
import { fakeApi, search } from "./test/fakeApi";

afterEach(() => {
  localStorage.clear();
  sessionStorage.clear();
  vi.unstubAllGlobals();
});

const FIELDS = new Map([
  [
    "roof_year",
    { key: "roof_year", label: "Roof replaced", kind: "number", unit: "year" } as unknown as Field,
  ],
]);

const part = (changes: Partial<AnswerPart>): AnswerPart => ({
  text: "",
  quote: null,
  source: null,
  tool: "costs",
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

const exchange = (changes: Partial<Exchange>): Exchange => ({
  question: "How old is the roof?",
  at: "2026-12-28T10:00:00Z",
  is_private_open: true,
  state: "done",
  problem: null,
  looked_up: [],
  parts: [],
  remarks: [],
  question_for_agent: null,
  follow_ups: [],
  model: "large",
  is_old: false,
  ...changes,
});

function show(answers: Exchange[], isOn = true) {
  const { model, asking, corrections, notes } = fakeApi([search()]);
  model.is_on = isOn;
  asking.exchanges = answers;
  const [onOpen, onModel] = [vi.fn(), vi.fn()];
  openChat({ search: 1, home: 1 });
  render(
    <QueryClientProvider client={new QueryClient()}>
      <HomeConversation
        search={1}
        home={1}
        name="Prøvevej 1"
        fields={FIELDS}
        onOpen={onOpen}
        onModel={onModel}
      />
    </QueryClientProvider>,
  );
  return { user: userEvent.setup(), asking, corrections, notes, onOpen, onModel };
}

it("asks by keyboard, with the budget only while the switch is on", async () => {
  const { user, asking } = show([]);
  await user.type(await screen.findByRole("textbox", { name: "Your question" }), "Why?{Enter}");
  await user.click(await screen.findByRole("checkbox", { name: /may see what you entered/ }));
  await user.type(screen.getByRole("textbox", { name: "Your question" }), "Why not?{Enter}");
  expect(asking.asked).toEqual([
    { text: "Why?", is_private_open: true },
    { text: "Why not?", is_private_open: false },
  ]);
});

it("shows each part with what it rests on, and with what is in doubt", async () => {
  const { user, onOpen } = show([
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
  ]);
  // Two parts rest on something, and the numbers behind them lead to the list below the answer.
  await user.click(await screen.findByRole("button", { name: "Source 1" }));
  expect(document.activeElement?.textContent).toContain("Taget er fra 2015");
  expect(screen.getByText("Taget er fra 2015").tagName).toBe("Q");
  expect(screen.getByText("2 sources")).toBeTruthy();
  expect(screen.getByText(/does not know this number: 700/)).toBeTruthy();
  expect(screen.getByText(/does not say where this is from/)).toBeTruthy();
  // The answer cannot make a link. Those that show lead to parts of the page of this home.
  expect(screen.getAllByRole("link").map((link) => link.getAttribute("href"))).toEqual([
    "/searches/1/homes/1#proof",
    "/searches/1/homes/1#costs",
  ]);
  await user.click(screen.getByRole("link", { name: "The costs" }));
  expect(onOpen).toHaveBeenCalledWith(1, "costs", 1);
});

it("says what the model looks at, and can stop it", async () => {
  const { user } = show([exchange({ state: "answering", looked_up: ["costs", "home"] })]);
  expect(await screen.findByText(/looks at: the costs, all fields/)).toBeTruthy();
  expect(screen.getByRole<HTMLButtonElement>("button", { name: "Ask" }).disabled).toBe(true);
  await user.click(screen.getByRole("button", { name: "Stop" }));
  expect(await screen.findByText("You stopped the answer.")).toBeTruthy();
});

it("adds a question that nobody can answer to the list for the agent", async () => {
  const { user, notes } = show([exchange({ question_for_agent: "Hvor gammelt er taget?" })]);
  await user.click(await screen.findByRole("button", { name: "Add to your questions" }));
  expect(await screen.findByText("It is on your list.")).toBeTruthy();
  await waitFor(() => {
    expect(notes()?.questions).toEqual([{ text: "Hvor gammelt er taget?", is_answered: false }]);
  });
});

it("asks nothing while the model is off", async () => {
  const { user, onModel } = show([], false);
  expect(await screen.findByText(/The model is off/)).toBeTruthy();
  expect(screen.getByRole<HTMLTextAreaElement>("textbox").disabled).toBe(true);
  await user.click(screen.getByRole("button", { name: "Open Model" }));
  expect(onModel).toHaveBeenCalled();
});

it("keeps the conversation, says what is old, and forgets it", async () => {
  const first = exchange({ question: "The first?", at: "2026-12-01T10:00:00Z", is_old: true });
  const { user } = show([first, exchange({ question: "The second?" })]);
  expect(await screen.findByRole("heading", { name: "The first?" })).toBeTruthy();
  expect(screen.getByText(/The data has changed since/)).toBeTruthy();
  await user.click(screen.getByRole("button", { name: "Delete this conversation" }));
  await waitFor(() => {
    expect(screen.queryByText("The second?")).toBeNull();
  });
});

it("saves a fact that a quote proves", async () => {
  const proven = part({
    text: "From 2015.",
    quote: "Taget er fra 2015",
    fact: { key: "roof_year", value: 2015 },
  });
  const { user, corrections } = show([exchange({ parts: [proven] })]);
  await user.click(await screen.findByRole("button", { name: "Save as Roof replaced: 2015" }));
  expect(corrections).toEqual([["roof_year", { value: 2015 }]]);
});

it("shows the photo that an answer rests on, as less certain", async () => {
  const photo = { url: "https://photos.example/kitchen", caption: "Køkken" };
  const { user } = show([
    exchange({ parts: [part({ text: "A photo shows a white kitchen.", tool: "photos", photo })] }),
  ]);
  const image = await screen.findByRole("img", { name: "Køkken" });
  expect(image.getAttribute("src")).toBe(photo.url);
  expect(image.getAttribute("referrerpolicy")).toBe("no-referrer");
  expect(screen.getByText(/less certain than a text/)).toBeDefined();
  await user.click(screen.getByRole("button", { name: "Source 1" }));
  expect(screen.getByRole("link", { name: "The photos" }).getAttribute("href")).toBe(
    "/searches/1/homes/1#photos",
  );
});

it("shows a comparison, asks a follow-up with one press, and copies the answer", async () => {
  const comparison = {
    columns: ["A month", "Now", "With 200.000 kr. more"],
    rows: [["Loan", "21.300 kr.", "20.400 kr."]],
  };
  const { user, asking } = show([
    exchange({
      parts: [
        part({ text: "It costs <less>.", comparison }),
        part({ text: "Or 700 kr.", doubts: ["unknown_number"], numbers: ["700"] }),
      ],
      follow_ups: ["And with 30 years?"],
    }),
  ]);
  const table = within(await screen.findByRole("region", { name: "Table: A month" }));
  expect(table.getByRole("rowheader", { name: "Loan" })).toBeTruthy();

  const copied: Record<string, Blob>[] = [];
  vi.stubGlobal(
    "ClipboardItem",
    vi.fn(function (content: Record<string, Blob>) {
      copied.push(content);
    }),
  );
  vi.spyOn(navigator.clipboard, "write").mockResolvedValue();
  await user.click(screen.getByRole("button", { name: "Copy the answer" }));
  expect(await screen.findByText("Copied")).toBeTruthy();
  expect(await copied[0]?.["text/plain"]?.text()).toContain("Loan\t21.300 kr.\t20.400 kr.");
  // A mail has no marks, so what is in doubt is in the text.
  expect(await copied[0]?.["text/plain"]?.text()).toContain("does not know this number: 700");
  expect(await copied[0]?.["text/html"]?.text()).toContain("<p>It costs &lt;less&gt;.</p><table");

  await user.click(screen.getByRole("button", { name: "And with 30 years?" }));
  expect(asking.asked).toEqual([{ text: "And with 30 years?", is_private_open: true }]);
});
