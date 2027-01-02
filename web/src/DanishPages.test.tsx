import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { App } from "./App";
import { LanguageRoot } from "./LanguageRoot";
import { fakeApi, search } from "./test/fakeApi";

/** Shows the app with the language that the server holds: Danish. */
function show(path: string, view = "table") {
  localStorage.setItem("boligradar:view", view);
  window.history.replaceState(null, "", path);
  const api = fakeApi([search({ name: "Øst" })]);
  api.language.code = "da";
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <LanguageRoot>{() => <App />}</LanguageRoot>
    </QueryClientProvider>,
  );
  return userEvent.setup();
}

afterEach(() => {
  vi.restoreAllMocks();
  document.documentElement.lang = "en";
});

describe("the other pages in Danish", () => {
  it("shows the homes of a search in a table", async () => {
    const user = show("/searches/1");
    expect(await screen.findByText("3 boliger")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Rediger søgning" })).toBeTruthy();
    expect(screen.getByRole("combobox", { name: "Gruppér efter" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Vis det, kravene skjuler" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Indsaml nu" })).toBeTruthy();
    expect(screen.getByRole("columnheader", { name: "Bolig" })).toBeTruthy();
    expect(screen.getByRole("columnheader", { name: "Type" })).toBeTruthy();
    expect(screen.getByRole("group", { name: "Visning" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Kort" }).getAttribute("aria-pressed")).toBe("false");
    await user.click(screen.getByRole("button", { name: "Kort" }));
    expect(await screen.findByText("1 bolig er ikke på kortet")).toBeTruthy();
  });

  it("shows the map, and what it needs", async () => {
    show("/searches/1", "map");
    expect(await screen.findByRole("button", { name: "Tegn et område" })).toBeTruthy();
    expect(screen.getByText("Gaderne mangler")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Hent kortet" })).toBeTruthy();
    expect(await screen.findByText(/Denne browser kan ikke vise kortet/)).toBeTruthy();
  });

  it("shows the editor of a search", async () => {
    show("/searches/1/edit");
    expect(await screen.findByRole("textbox", { name: "Søgningens navn" })).toBeTruthy();
    expect(screen.getByRole("group", { name: "Boligtyper" })).toBeTruthy();
    for (const part of ["Områder", "Budget", "Steder og ture", "Krav", "Ønsker", "Dine egne spørgsmål"]) {
      expect(screen.getByRole("region", { name: part })).toBeTruthy();
    }
    expect(screen.getByRole("button", { name: "Tegn et område" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Tilføj et område" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Vis 3 boliger" })).toBeTruthy();
  });

  it("shows each window", async () => {
    const open = async (name: string) => {
      cleanup();
      const user = show("/searches/1");
      await screen.findByText("3 boliger");
      await user.click(screen.getByRole("button", { name }));
      return within(await screen.findByRole("dialog"));
    };

    const model = await open("Model");
    expect(model.getByText(/Modellen er slået fra/)).toBeTruthy();

    const keys = await open("Nøgler");
    expect(keys.getByRole("heading", { name: "Nøgler" })).toBeTruthy();
    expect(keys.getByText("Uden den:")).toBeTruthy();

    const reports = await open("Rapporter");
    expect(reports.getByRole("heading", { name: "Rapporter" })).toBeTruthy();
    expect(reports.getByText("Mappe, der overvåges")).toBeTruthy();

    const data = await open("Data");
    expect(data.getByRole("heading", { name: "Data" })).toBeTruthy();
    expect(data.getByRole("region", { name: "Køreplaner" })).toBeTruthy();
    expect(
      within(data.getByRole("region", { name: "Kort" })).getByText(
        /Filen er Danmark, klippet ud af det daglige verdenskort fra Protomaps\./,
      ),
    ).toBeTruthy();

    cleanup();
    const shortcutsUser = show("/searches/1");
    await screen.findByText("3 boliger");
    await shortcutsUser.keyboard("?");
    const keyboard = within(await screen.findByRole("dialog"));
    expect(keyboard.getByRole("heading", { name: "Tastatur" })).toBeTruthy();
    expect(keyboard.getByText("Åbn en søgning")).toBeTruthy();

    const activity = await open("Aktivitet");
    expect(activity.getByRole("heading", { name: "Aktivitet" })).toBeTruthy();
    expect(activity.getByText("Intet kører, og intet venter.")).toBeTruthy();
  });

  it("opens the chat about the homes of a search by keyboard", async () => {
    const user = show("/searches/1");
    await screen.findByText("3 boliger");
    await user.keyboard("a");
    expect(await screen.findByRole("textbox", { name: "Dit spørgsmål" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Gør lille" })).toBeTruthy();
    expect(screen.getByText(/Modellen er slukket/)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Åbn Model" })).toBeTruthy();
    expect(screen.getByText("Fx: Hvilke tre har den bedste have til børn, og hvorfor?")).toBeTruthy();
  });
});
