import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";

import type { Field } from "./api";
import type { AnswerPart, Exchange } from "./ask";
import { openChat } from "./chats";
import { HomeConversation } from "./HomeConversation";
import { fakeApi, search } from "./test/fakeApi";

type Asking = ReturnType<typeof fakeApi>["asking"];

afterEach(() => {
  localStorage.clear();
  sessionStorage.clear();
  vi.unstubAllGlobals();
});

const FIELDS = new Map([
  [
    "roof_year",
    {
      key: "roof_year",
      label: { key: "raw", values: ["Roof replaced"] },
      kind: "number",
      unit: "year",
    } as unknown as Field,
  ],
]);

const part = (changes: Partial<AnswerPart>): AnswerPart => ({
  form: "paragraph",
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

function show(answers: Exchange[], isOn = true, beforeRender?: (asking: Asking) => void) {
  const { model, asking, corrections, notes } = fakeApi([search()]);
  model.is_on = isOn;
  asking.exchanges = answers;
  beforeRender?.(asking);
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
  await user.click(await screen.findByRole("button", { name: "Sees your entries" }));
  expect(screen.getByRole("button", { name: "Private" }).title).toContain("The model does not see");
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
  // The label at the end of a statement opens the quote. Escape closes it, and only it.
  await user.click(await screen.findByRole("button", { name: "Source: Listing" }));
  // The answer is in English, and the quote stays in Danish, as in its source.
  const quote = screen.getByText("Taget er fra 2015");
  expect(quote.tagName).toBe("Q");
  expect(quote.getAttribute("lang")).toBe("da");
  expect(screen.getByRole("link").getAttribute("href")).toBe("/searches/1/homes/1#proof");
  await user.keyboard("{Escape}");
  expect(screen.queryByText("Taget er fra 2015")).toBeNull();
  expect(document.activeElement?.textContent).toBe("Listing");
  expect(screen.getByRole("note", { name: "In doubt" }).textContent).toBe(
    "Boligradar does not know this number: 700. The model does not say where this is from.",
  );
  expect(screen.getAllByRole("button", { name: "About this doubt" })).toHaveLength(2);
  // The answer cannot make a link. The one that shows leads to a part of the page of this home.
  expect(screen.queryByRole("link")).toBeNull();
  await user.click(screen.getByRole("button", { name: "Source: Costs" }));
  await user.click(screen.getByRole("link", { name: "The costs" }));
  expect(onOpen).toHaveBeenCalledWith(1, "costs", 1);
});

it("shows one text with headings and lists, and each reason of doubt once", async () => {
  const lost = { tool: null, doubts: ["no_basis" as const] };
  const { user } = show([
    exchange({
      parts: [
        part({ text: "It costs more.", form: "paragraph" }),
        part({ text: "The loan is larger.", form: "sentence" }),
        part({ text: "What to look at", form: "heading", tool: null }),
        part({ text: "Roof: it is old.", form: "item", ...lost }),
        part({ text: "It leaks.", form: "sentence", ...lost }),
        part({ text: "Garden: it is wet.", form: "item", ...lost }),
      ],
    }),
  ]);
  expect(await screen.findByRole("heading", { level: 4, name: "What to look at" })).toBeTruthy();
  const items = screen.getAllByRole("listitem").map((item) => item.textContent);
  expect(items).toHaveLength(2);
  expect(items[0]).toContain("Roof: it is old.");
  expect(items[0]).toContain("It leaks.");
  // Two sentences beside each other rest on the same thing, so its name stands once.
  expect(screen.getAllByRole("button", { name: "Source: Costs" })).toHaveLength(1);
  expect(screen.getByRole("note").textContent).toBe("The model does not say where this is from.");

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
  const text = await copied[0]?.["text/plain"]?.text();
  expect(text).toContain(
    "It costs more. The loan is larger.\n\nWhat to look at\n\n- Roof: it is old. (The model",
  );
  expect(await copied[0]?.["text/html"]?.text()).toContain(
    "<h4>What to look at</h4><ul><li>Roof: it is old.",
  );
});

it("says what the model looks at, and can stop it", async () => {
  const { user } = show([exchange({ state: "answering", looked_up: ["costs", "home"] })]);
  expect(await screen.findByText(/looks at: the costs, all fields/)).toBeTruthy();
  expect(screen.queryByRole("button", { name: "Ask" })).toBeNull();
  await user.click(screen.getByRole("button", { name: "Stop" }));
  expect(await screen.findByText("You stopped the answer.")).toBeTruthy();
});

it("adds a question that nobody can answer to the list for the agent", async () => {
  const { user, notes } = show([
    exchange({
      question_for_agent: { danish: "Hvor gammelt er taget?", english: "How old is the roof?" },
    }),
  ]);
  await user.click(await screen.findByRole("button", { name: "Add to your questions" }));
  expect(await screen.findByText("It is on your list.")).toBeTruthy();
  await waitFor(() => {
    expect(notes()?.questions).toEqual([{ text: "Hvor gammelt er taget?", is_answered: false }]);
  });
});

it("keeps the question for the agent in Danish, with the English beside it on an English page", async () => {
  const question = { danish: "Hvor gammelt er taget?", english: "How old is the roof?" };
  // The page keeps the last language, so that its first paint is already in it.
  localStorage.setItem("boligradar:language", "da");
  const danish = fakeApi([search()]);
  danish.language.code = "da";
  danish.asking.exchanges = [exchange({ question: "What does it cost?", question_for_agent: question })];
  openChat({ search: 1, home: 1 });
  const inDanish = render(
    <QueryClientProvider client={new QueryClient()}>
      <HomeConversation
        search={1}
        home={1}
        name="Prøvevej 1"
        fields={FIELDS}
        onOpen={vi.fn()}
        onModel={vi.fn()}
      />
    </QueryClientProvider>,
  );
  const danishQuestion = await inDanish.findByText("Hvor gammelt er taget?");
  expect(danishQuestion.getAttribute("lang")).toBe("da");
  expect(inDanish.queryByText("How old is the roof?")).toBeNull();
  inDanish.unmount();

  localStorage.setItem("boligradar:language", "en");
  const english = fakeApi([search()]);
  english.asking.exchanges = [exchange({ question: "What does it cost?", question_for_agent: question })];
  openChat({ search: 1, home: 1 });
  const inEnglish = render(
    <QueryClientProvider client={new QueryClient()}>
      <HomeConversation
        search={1}
        home={1}
        name="Prøvevej 1"
        fields={FIELDS}
        onOpen={vi.fn()}
        onModel={vi.fn()}
      />
    </QueryClientProvider>,
  );
  expect(await inEnglish.findByText("Hvor gammelt er taget?")).toBeTruthy();
  expect(inEnglish.getByText("How old is the roof?")).toBeTruthy();
});

it("shows a question from before in Danish, also on an English page", async () => {
  // An answer from before this change holds only the Danish question, so no English stands beside it.
  localStorage.setItem("boligradar:language", "en");
  const english = fakeApi([search()]);
  english.asking.exchanges = [
    exchange({
      question: "What does it cost?",
      question_for_agent: { danish: "Hvor gammelt er taget?", english: null },
    }),
  ];
  openChat({ search: 1, home: 1 });
  const shown = render(
    <QueryClientProvider client={new QueryClient()}>
      <HomeConversation
        search={1}
        home={1}
        name="Prøvevej 1"
        fields={FIELDS}
        onOpen={vi.fn()}
        onModel={vi.fn()}
      />
    </QueryClientProvider>,
  );
  expect(await shown.findByText("Hvor gammelt er taget?")).toBeTruthy();
  expect(shown.queryByText("How old is the roof?")).toBeNull();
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
  await user.click(screen.getByRole("button", { name: "Source: Photo" }));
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

it("shows a question that goes out while the conversation is still on its way", async () => {
  let isFirst = true;
  let deliver = () => {};
  const late = new Promise<void>((resolve) => {
    deliver = resolve;
  });
  const { user } = show([], true, (asking) => {
    const inner = globalThis.fetch;
    vi.stubGlobal("fetch", (path: string, options: RequestInit = {}) =>
      answerLate(path, options, inner, asking),
    );
  });
  async function answerLate(path: string, options: RequestInit, inner: typeof fetch, asking: Asking) {
    const response = await inner(path, options);
    if (path.endsWith("/questions") && (options.method ?? "GET") === "GET" && isFirst) {
      isFirst = false;
      await late; // It was answered before the question, and arrives after it.
    }
    if (options.method === "POST") {
      asking.exchanges = [exchange({ question: "Why?", state: "answering", parts: [] })];
      setTimeout(deliver, 10);
    }
    return response;
  }
  await user.type(await screen.findByRole("textbox", { name: "Your question" }), "Why?{Enter}");
  expect(await screen.findByRole("heading", { name: "Why?" })).toBeTruthy();
});
