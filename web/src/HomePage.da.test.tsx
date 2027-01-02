import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";

import { App } from "./App";
import { LanguageRoot } from "./LanguageRoot";
import type { House } from "./api";
import { formatDate } from "./format";
import { texts } from "./texts";
import { fakeApi, search } from "./test/fakeApi";

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
  document.documentElement.lang = "en";
});

/** Shows the page of one home in Danish, as a user who chose the language on the server. */
function show(details: Partial<House> = {}) {
  window.history.replaceState(null, "", "/searches/1/homes/1");
  const api = fakeApi([search()], undefined, details);
  api.language.code = "da";
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <LanguageRoot>{() => <App />}</LanguageRoot>
    </QueryClientProvider>,
  );
  return userEvent.setup();
}

it("shows the home page in Danish, with the head, the sections and the chat", async () => {
  const user = show({
    prices: [
      {
        status: "for_sale",
        source: "danbolig",
        change: null,
        since: "2026-06-02T12:00:00Z",
        price: 3_250_000,
      },
    ],
    notes: { text: "", questions: [{ text: "Hvor gammelt er taget?", is_answered: false }] },
  });
  // The head: the tools, the type of the home and the name of the parts.
  await screen.findByRole("heading", { level: 1, name: "Prøvevej 1" });
  expect(screen.getByRole("button", { name: "Tilbage" })).toBeTruthy();
  expect(screen.getByRole("button", { name: "Forrige" })).toBeTruthy();
  expect(screen.getByText("Nummer 1 af 3")).toBeTruthy();
  expect(screen.getByText("8000 Aarhus C, villa")).toBeTruthy();
  const contents = within(screen.getByRole("navigation", { name: "Dele af siden" }));
  expect(contents.getAllByRole("link").map((link) => link.querySelector("b")?.textContent)).toEqual([
    "Boligen",
    "Risici og regler",
    "Udgifter",
    "Nabolag",
    "Vurdering",
    "Forbered en fremvisning",
    "Dokumenter",
    "Kilder",
  ]);
  // The key facts and the price history, with dates in Danish.
  expect(screen.getByText("Om måneden")).toBeTruthy();
  expect(screen.getByText("Prishistorik")).toBeTruthy();
  expect(screen.getByText(formatDate("2026-06-02T12:00:00Z"))).toBeTruthy();
  // The sections that the user writes in.
  expect(screen.getByRole("region", { name: "Dine noter" })).toBeTruthy();
  expect(screen.getByRole("heading", { name: "Spørgsmål til ejendomsmægleren" })).toBeTruthy();
  // The email to the agent, with the reports and with the open question, in Danish.
  const mail = screen.getAllByRole("link", { name: texts().home.agentMail.write });
  expect(mail).toHaveLength(2);
  for (const link of mail) expect(link.getAttribute("href")).toMatch(/^mailto:\?subject=/);
  expect(screen.getByRole("button", { name: "Forbered en fremvisning" })).toBeTruthy();
  expect(screen.getByRole("region", { name: "Tidligere salg" })).toBeTruthy();
  expect(screen.getByRole("heading", { name: "Adresse" })).toBeTruthy();
  expect(
    screen.getByRole("region", { name: "Hvad teksterne, billederne og rapporterne siger" }),
  ).toBeTruthy();
  // The chat about the home, by keyboard.
  await user.keyboard("a");
  await waitFor(() => {
    expect(screen.getByRole("textbox", { name: "Dit spørgsmål" })).toBeTruthy();
  });
  expect(screen.getByText("Fx: Hvad hvis vi betaler 200.000 kr. mere i udbetaling?")).toBeTruthy();
  expect(screen.getByRole("button", { name: "Spørg" })).toBeTruthy();
});

it("shows what the seller says about the home in Danish", async () => {
  show({
    listing: {
      source: "home",
      url: "https://home.example/1",
      own: true,
      agent: null,
      posted: "2026-06-02",
      email: null,
      shop: null,
      case_number: null,
    },
  });
  const said = await screen.findByText(/^home sælger denne bolig/);
  expect(said.textContent).toContain(`til salg siden ${formatDate("2026-06-02")}`);
  expect(said.textContent).toContain("Se annoncen med billederne");
});
