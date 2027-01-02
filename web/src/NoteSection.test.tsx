import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";

import type { House } from "./api";
import { NoteSection } from "./NoteSection";
import { useNoteBook } from "./noteBook";
import { fakeApi, house, row, search } from "./test/fakeApi";

const AGENT = "salg@maegler.example";
const SHOP = "Nybolig Prøveby";
const FIRST = "How old is the roof?";
const SECOND = "Er der fælleslån i foreningen?";
const QUESTIONS = [
  { text: FIRST, is_answered: false },
  { text: "hvor gammelt er TAGET", is_answered: true },
  { text: SECOND, is_answered: false },
];

function home(changes: Partial<House> = {}): House {
  return house(row(1), {
    notes: { text: "", questions: QUESTIONS },
    listing: {
      source: "Nybolig",
      url: "https://listing.example/1",
      own: true,
      agent: "Nybolig",
      posted: null,
      email: AGENT,
      shop: SHOP,
      case_number: "n8912340000567",
    },
    ...changes,
  });
}

function show(of: House) {
  fakeApi([search()]);
  render(
    <QueryClientProvider client={new QueryClient()}>
      <NoteWithBook house={of} />
    </QueryClientProvider>,
  );
  return { user: userEvent.setup() };
}

function NoteWithBook({ house }: { house: House }) {
  const book = useNoteBook(house);
  return <NoteSection house={house} book={book} />;
}

it("opens a Danish email to the agent with the open questions as a numbered list", async () => {
  show(home());
  const link = await screen.findByRole("link", { name: "Write to the agent" });
  const mail = new URL(link.getAttribute("href") ?? "");
  expect(mail.pathname).toBe(AGENT);
  expect(mail.searchParams.get("subject")).toBe(
    "Spørgsmål til Prøvevej 1, 8000 Aarhus C (sag n8912340000567)",
  );
  expect(mail.searchParams.get("body")).toBe(
    [
      "Hej",
      "",
      "Jeg er interesseret i boligen Prøvevej 1, 8000 Aarhus C (sag n8912340000567), og har nogle spørgsmål:",
      "",
      "1. How old is the roof?",
      "2. Er der fælleslån i foreningen?",
      "",
      "Venlig hilsen",
    ].join("\n"),
  );
  expect(screen.getByText(/Boligradar sends nothing/)).toBeTruthy();
  // The note names the shop that the email goes to, never the head office of the chain.
  expect(screen.getByText(/to Nybolig Prøveby/)).toBeTruthy();
});

it("answers the questions by keyboard, and the email follows at once", async () => {
  const { user } = show(home());
  const mail = () => screen.getByRole("link", { name: "Write to the agent" });
  const first = new URL(mail().getAttribute("href") ?? "");
  const answered = screen.getByRole("checkbox", { name: FIRST }) as HTMLInputElement;
  answered.focus();
  await user.keyboard(" "); // answer the first open question by keyboard
  expect(answered.checked).toBe(true);
  const second = new URL(mail().getAttribute("href") ?? "");
  expect(second.searchParams.get("body")).not.toBe(first.searchParams.get("body"));
  expect(second.searchParams.get("body")).toContain(`1. ${SECOND}`);
  await user.keyboard(" "); // the question stays open again
  expect(answered.checked).toBe(false);
  expect(new URL(mail().getAttribute("href") ?? "").searchParams.get("body")).toContain(`2. ${SECOND}`);
});

it("has no link when every question is answered", () => {
  const answered = QUESTIONS.map((one) => ({ ...one, is_answered: true }));
  show(home({ notes: { text: "", questions: answered } }));
  expect(screen.queryByRole("link", { name: "Write to the agent" })).toBeNull();
});

it("opens the email without a recipient, says why, and links to the listing", () => {
  show(home({ listing: { ...home().listing, email: null } }));
  const mail = new URL(screen.getByRole("link", { name: "Write to the agent" }).getAttribute("href") ?? "");
  expect(mail.pathname).toBe("");
  expect(screen.getByText(/we know no address of the shop that sells this home/)).toBeTruthy();
  expect(screen.getByRole("link", { name: "Open the listing" }).getAttribute("href")).toBe(
    "https://listing.example/1",
  );
});

it("copies the subject and the body by keyboard, and says that it did", async () => {
  const writeText = vi.spyOn(navigator.clipboard, "writeText").mockResolvedValue();
  const { user } = show(home());
  const link = screen.getByRole("link", { name: "Write to the agent" });
  link.focus();
  expect(document.activeElement).toBe(link);
  await user.tab();
  const button = screen.getByRole("button", { name: "Copy the email" });
  expect(document.activeElement).toBe(button);
  await user.keyboard("{Enter}");
  expect(writeText).toHaveBeenCalledWith(
    [
      "Spørgsmål til Prøvevej 1, 8000 Aarhus C (sag n8912340000567)",
      "",
      "Hej",
      "",
      "Jeg er interesseret i boligen Prøvevej 1, 8000 Aarhus C (sag n8912340000567), og har nogle spørgsmål:",
      "",
      "1. How old is the roof?",
      "2. Er der fælleslån i foreningen?",
      "",
      "Venlig hilsen",
    ].join("\n"),
  );
  expect(await screen.findByText("Copied.")).toBeTruthy();
});
