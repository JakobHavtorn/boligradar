import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";

import { App } from "./App";
import { formatDate } from "./format";
import { LanguageRoot } from "./LanguageRoot";
import { browserLanguage, type Language } from "./language";
import { fakeApi, search } from "./test/fakeApi";

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
  document.documentElement.lang = "en";
});

function show(chosen: Language | null = null) {
  window.history.replaceState(null, "", "/searches/1");
  const api = fakeApi([search({ name: "East" })]);
  api.language.code = chosen;
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <LanguageRoot>{() => <App />}</LanguageRoot>
    </QueryClientProvider>,
  );
  return { api, user: userEvent.setup() };
}

it("changes the page to Danish at once, and keeps the choice on the server", async () => {
  const { api, user } = show();
  await screen.findByRole("navigation", { name: "Searches" });
  await user.selectOptions(screen.getByRole("combobox", { name: "Language" }), "da");
  expect(await screen.findByRole("navigation", { name: "Søgninger" })).toBeTruthy();
  expect(screen.getByRole("button", { name: "Ny søgning" })).toBeTruthy();
  expect(api.language.code).toBe("da");
  expect(document.documentElement.lang).toBe("da");
  expect(localStorage.getItem("boligradar:language")).toBe("da");
  expect(formatDate("2026-12-30")).toBe("30. dec. 2026");
});

it("tells the server the language of the browser, so that a model writes in it before the user chooses", async () => {
  vi.stubGlobal("navigator", { ...navigator, languages: ["da-DK"] });
  const { api } = show();
  expect(await screen.findByRole("navigation", { name: "Søgninger" })).toBeTruthy();
  expect(await screen.findByRole("button", { name: "Aktivitet" })).toBeTruthy();
  await waitFor(() => {
    expect(api.language.code).toBe("da");
  });
});

it("shows the language that the server holds, also when the browser has another", async () => {
  vi.stubGlobal("navigator", { ...navigator, languages: ["en-GB"] });
  show("da");
  expect(await screen.findByRole("navigation", { name: "Søgninger" })).toBeTruthy();
});

it.each([
  [["da-DK", "en"], "da"],
  [["de-DE", "en-US"], "en"],
  [["fr-FR"], "en"],
])("takes %j from the browser as %s until the user chooses", (languages, expected) => {
  vi.stubGlobal("navigator", { ...navigator, languages });
  expect(browserLanguage()).toBe(expected);
});
