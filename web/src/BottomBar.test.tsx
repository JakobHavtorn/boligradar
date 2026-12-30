import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it } from "vitest";

import type { House } from "./api";
import { App } from "./App";
import type { AnswerPart, Exchange } from "./ask";
import { fakeApi, house, row, search } from "./test/fakeApi";

const part = (text: string, tool = "costs"): AnswerPart => ({
  form: "paragraph",
  text,
  quote: null,
  source: null,
  tool,
  doubts: [],
  numbers: [],
  fact: null,
  photo: null,
  homes: [],
  quoted_home: null,
  table: null,
  comparison: null,
});

const exchange = (changes: Partial<Exchange> = {}): Exchange => ({
  question: "What does it cost?",
  at: "2026-12-28T10:00:00Z",
  is_private_open: true,
  state: "done",
  problem: null,
  looked_up: [],
  parts: [part("It costs a lot.")],
  remarks: [],
  question_for_agent: null,
  follow_ups: [],
  model: "large",
  is_old: false,
  ...changes,
});

function show(path: string, exchanges: Exchange[] = [], details: Partial<House> = {}) {
  localStorage.setItem("boligradar:view", "table");
  window.history.replaceState(null, "", path);
  const { model, asking } = fakeApi([search({ name: "East" }), search({ name: "West" })], undefined, details);
  model.is_on = true;
  asking.exchanges = exchanges;
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const open = () =>
    render(
      <QueryClientProvider client={client}>
        <App />
      </QueryClientProvider>,
    );
  open();
  const answer = async (changed: Exchange) => {
    asking.exchanges = [changed];
    await act(() => client.invalidateQueries({ queryKey: ["questions"] }));
  };
  return { user: userEvent.setup(), asking, open, answer };
}
const question = () => screen.findByRole("textbox", { name: "Your question" });
const place = (name: string) => screen.queryByRole("button", { name });
const heading = (name: string) => screen.findByRole("heading", { level: 1, name });

it("opens with a key, and Escape gives the focus back", async () => {
  const { user, asking } = show("/searches/1/homes/2");
  await heading("Prøvevej 2");
  const next = screen.getByRole("button", { name: "Next" });
  next.focus();
  await user.keyboard("a");
  expect(document.activeElement).toBe(await question());
  expect(screen.getByRole("region", { name: "Prøvevej 2" })).toBeTruthy();
  // These are keys of the page too. They would go to another home, or pick this one.
  await user.keyboard("jkxa 1?");
  expect(window.location.pathname).toBe("/searches/1/homes/2");
  expect(screen.getByRole("button", { name: "Pick to compare" })).toBeTruthy();
  await user.keyboard("{Enter}");
  expect(asking.asked).toEqual([{ text: "jkxa 1?", is_private_open: true }]);
  await user.keyboard("{Escape}");
  expect(screen.queryByRole("region", { name: "Prøvevej 2" })).toBeNull();
  expect(document.activeElement).toBe(next);
  expect(window.location.pathname).toBe("/searches/1/homes/2");
});

it("keeps its subject when the page shows another home, and changes it with one press", async () => {
  const { user } = show("/searches/1/homes/1");
  await heading("Prøvevej 1");
  await user.click(screen.getByRole("button", { name: "Ask about this home" }));
  await user.click(screen.getByRole("heading", { level: 1 }));
  await user.click(screen.getByRole("button", { name: "Next" }));
  await heading("Prøvevej 2");
  const box = within(screen.getByRole("region", { name: "Prøvevej 1" }));
  expect(await box.findByText(/The page shows Prøvevej 2/)).toBeTruthy();
  await user.click(box.getByRole("button", { name: "Ask about Prøvevej 2" }));
  expect(screen.getByRole("region", { name: "Prøvevej 2" }).textContent).not.toContain("The page shows");
  // At most one box is open. The place of the other one opens it, and a second press makes it small.
  await user.click(screen.getByRole("button", { name: "Prøvevej 1" }));
  expect(screen.queryByRole("region", { name: "Prøvevej 2" })).toBeNull();
  await user.click(screen.getByRole("button", { name: "Prøvevej 1" }));
  expect(screen.queryByRole("region", { name: "Prøvevej 1" })).toBeNull();
  expect(place("Prøvevej 2")).toBeTruthy();
});

it("comes back after a reload with its size and what the user typed", async () => {
  const { user, open } = show("/searches/1");
  await user.click(await screen.findByRole("button", { name: "Ask about these homes" }));
  await user.type(await question(), "Which one");
  await user.click(screen.getByRole("button", { name: "Make large" }));
  cleanup();
  open();
  expect(await screen.findByRole("region", { name: "East" })).toBeTruthy();
  expect((await question()).textContent).toBe("Which one");
  await user.click(screen.getByRole("button", { name: "Make normal" }));
  await user.click(screen.getByRole("button", { name: "Close this conversation" }));
  expect(document.activeElement).toBe(screen.getByRole("button", { name: "Ask about these homes" }));
  expect(within(screen.getByRole("group", { name: "Conversations" })).queryByRole("button")).toBeNull();
});

it("shows that the model answers, and says a new answer once", async () => {
  const { user, answer } = show("/searches/1/homes/1", [exchange()]);
  await heading("Prøvevej 1");
  await user.keyboard("a");
  const spoken = document.querySelector("[aria-live=polite].visually-hidden");
  await screen.findByRole("heading", { name: "What does it cost?" });
  expect(spoken?.textContent).toBe("");
  const second = { question: "And heating?", at: "2026-12-28T11:00:00Z" };
  await answer(exchange({ ...second, state: "answering", parts: [part("Heating")] }));
  expect(place("Prøvevej 1, the model answers")).toBeTruthy();
  expect(spoken?.textContent).toBe("");
  await answer(exchange({ ...second, parts: [part("Heating costs less.")] }));
  expect(spoken?.textContent).toBe("About Prøvevej 1: Heating costs less.");
  expect(place("Prøvevej 1")).toBeTruthy();

  await user.keyboard("{Escape}");
  await answer(exchange({ at: "2026-12-28T12:00:00Z" }));
  expect(place("Prøvevej 1, new answer")).toBeTruthy();
  expect(spoken?.textContent).toBe("A new answer about Prøvevej 1 waits.");
  await user.click(screen.getByRole("button", { name: "Prøvevej 1, new answer" }));
  await waitFor(() => {
    expect(place("Prøvevej 1")).toBeTruthy();
  });
});

it("does not call an answer new that was there before", async () => {
  const { user } = show("/searches/1/homes/1", [exchange()]);
  await heading("Prøvevej 1");
  await user.keyboard("a{Escape}");
  await waitFor(() => {
    expect(sessionStorage.getItem("boligradar:chats")).toContain(exchange().at);
  });
  expect(place("Prøvevej 1")).toBeTruthy();
});

it("goes from an answer to the part of the page of its home, and stays open", async () => {
  const { user } = show("/searches/1/homes/1", [exchange()]);
  await heading("Prøvevej 1");
  await user.keyboard("a");
  await screen.findByRole("button", { name: "Source: Costs" });
  await user.click(screen.getByRole("button", { name: "Next" }));
  await heading("Prøvevej 2");
  await user.click(screen.getByRole("button", { name: "Source: Costs" }));
  await user.click(screen.getByRole("link", { name: "The costs" }));
  await heading("Prøvevej 1");
  expect(window.location.hash).toBe("#costs");
  expect(screen.getByRole("region", { name: "Prøvevej 1" })).toBeTruthy();
});

it("opens the proof of an answer, which is folded", async () => {
  const quoted = { ...part("It is from 2015."), quote: "Taget er fra 2015", source: "danbolig" };
  const corrections = [{ key: "roof_year", label: "Roof replaced", value: 2015 }];
  const reading = { ...house(row(1)).reading, corrections };
  const { user } = show("/searches/1/homes/1", [exchange({ parts: [quoted] })], { reading });
  await heading("Prøvevej 1");
  await user.keyboard("a");
  await user.click(await screen.findByRole("button", { name: "Source: Listing" }));
  await user.click(screen.getByRole("link", { name: /^The text of/ }));
  expect(document.getElementById("proof")?.closest("details")?.open).toBe(true);
});

it("names the search of a home from another search", async () => {
  const { user } = show("/searches/1/homes/1");
  await heading("Prøvevej 1");
  await user.keyboard("a{Escape}2");
  await waitFor(() => {
    expect(place("Prøvevej 1, 8000 Aarhus C, in East")).toBeTruthy();
  });
});

it("puts conversations in a menu when they do not fit", async () => {
  let resize: (width: number) => void = () => undefined;
  const original = globalThis.ResizeObserver;
  globalThis.ResizeObserver = class {
    constructor(private readonly tell: ResizeObserverCallback) {}
    observe(element: Element) {
      if (!element.matches(".places")) return;
      resize = (width) => {
        this.tell([{ contentRect: { width } } as ResizeObserverEntry], this);
      };
    }
    unobserve() {}
    disconnect() {}
  };
  const { user } = show("/searches/1/homes/1");
  for (const id of [1, 2, 3]) {
    await heading(`Prøvevej ${id}`);
    await user.keyboard("a{Escape}j");
  }
  act(() => {
    resize(300);
  });
  globalThis.ResizeObserver = original;
  expect(place("Prøvevej 1")).toBeNull();
  expect(place("Prøvevej 3")).toBeTruthy();
  await user.click(screen.getByRole("button", { name: "2 more" }));
  expect(place("Prøvevej 1")).toBeTruthy();
  await user.keyboard("{Escape}");
  expect(place("Prøvevej 1")).toBeNull();
  await user.keyboard("{Enter}");
  await user.click(screen.getByRole("button", { name: "Prøvevej 1" }));
  expect(await screen.findByRole("region", { name: "Prøvevej 1" })).toBeTruthy();
  // The one in the box has a place outside the menu.
  expect(place("Prøvevej 1")).toBeTruthy();
  expect(place("Prøvevej 3")).toBeNull();
});

it("asks about all searches, and each home of an answer opens in the search that the model looked in", async () => {
  const both = exchange({
    question: "Which is largest?",
    looked_up: ["searches", "find_homes"],
    parts: [
      {
        ...part("In West, Prøvevej 2 is the largest.", "find_homes"),
        homes: [{ id: 2, address: "Prøvevej 2, 8000 Aarhus C", search: 2 }],
      },
      {
        ...part("Prøvevej 2 scores 81.", "find_homes"),
        doubts: ["no_search"],
        homes: [{ id: 2, address: "Prøvevej 2, 8000 Aarhus C", search: 2 }],
      },
    ],
  });
  const { user, asking } = show("/searches/1", [both]);
  await user.click(await screen.findByRole("button", { name: "All searches" }));
  const box = within(screen.getByRole("region", { name: "All searches" }));
  expect(box.getByText("The homes of all 2 searches")).toBeTruthy();
  expect(box.getByText(/The model may see what you entered in all searches/)).toBeTruthy();
  expect(box.getAllByText(/does not name that search/).length).toBeGreaterThan(0);
  await user.type(box.getByRole("textbox", { name: "Your question" }), "Which is cheapest?{Enter}");
  expect(asking.paths).toEqual(["/api/questions"]);
  await user.click(box.getAllByRole("link", { name: "Prøvevej 2" })[0] as HTMLElement);
  await waitFor(() => {
    expect(window.location.pathname).toBe("/searches/2/homes/2");
  });
});
