import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { App } from "./App";
import { DocumentSection } from "./DocumentSection";
import type { Waiting } from "./reports";
import { fakeApi, house, row, search } from "./test/fakeApi";

const WAITING: Waiting = {
  files: [
    {
      id: 4,
      name: "tilstandsrapport.pdf",
      found: "2026-12-30T10:00:00Z",
      suggestion: {
        kind: "condition",
        homes: [2],
        period_start: "2026-03-01",
        period_end: "2026-09-01",
        problem: null,
      },
    },
    {
      id: 5,
      name: "andet.pdf",
      found: "2026-12-30T10:00:00Z",
      suggestion: {
        kind: null,
        homes: [],
        period_start: null,
        period_end: null,
        problem: null,
      },
    },
  ],
  homes: [
    { id: 1, street: "Prøvevej 1", postcode: "8000", is_apartment: false },
    { id: 2, street: "Prøvevej 2, 1. tv.", postcode: "8000", is_apartment: true },
  ],
  problem: null,
};

function open() {
  const user = userEvent.setup();
  render(
    <QueryClientProvider client={new QueryClient()}>
      <App />
    </QueryClientProvider>,
  );
  return user;
}

describe("reports in a watched folder", () => {
  it("says why it cannot look in the folder", async () => {
    const api = fakeApi([search()]);
    const problem = "This computer does not let Boligradar read the folder.";
    Object.assign(api.reports, { folder: "/reports", waiting: { files: [], homes: [], problem } });
    const user = open();
    // By keyboard, as for each change of the page.
    (await screen.findByRole("button", { name: "Reports" })).focus();
    await user.keyboard("{Enter}");
    const dialog = within(await screen.findByRole("dialog", { name: "Reports" }));
    expect((await dialog.findByRole("alert")).textContent).toBe(problem);
    expect(dialog.queryByText("No new report waits.")).toBeNull();
  });

  it("is off until the user chooses a folder", async () => {
    const { reports } = fakeApi([search()]);
    window.history.replaceState(null, "", "/searches/1");
    const user = open();
    await user.click(await screen.findByRole("button", { name: "Reports" }));
    const dialog = within(screen.getByRole("dialog", { name: "Reports" }));
    expect(dialog.getByText("Off until you choose a folder.")).toBeTruthy();
    const box = dialog.getByRole("textbox", { name: "Folder to watch" });
    await user.clear(box); // The box holds the default folder until the user chooses another.
    await user.type(box, "~/Rapporter");
    await user.click(dialog.getByRole("button", { name: "Watch" }));
    await waitFor(() => {
      expect(reports.folder).toBe("~/Rapporter");
    });
  });

  it("suggests the home that page 1 names, asks about the part of an apartment, and ignores a file", async () => {
    const { reports } = fakeApi([search()]);
    Object.assign(reports, { folder: "/Rapporter", waiting: WAITING });
    window.history.replaceState(null, "", "/searches/1");
    const user = open();
    await user.click(await screen.findByRole("button", { name: "Reports (2 new)" }));
    const first = within(await screen.findByRole("article", { name: "tilstandsrapport.pdf" }));
    expect(first.getByText(/Page 1 names Prøvevej 2, 1. tv., 8000/)).toBeTruthy();
    expect(
      (first.getByRole("combobox", { name: "Home for tilstandsrapport.pdf" }) as HTMLSelectElement).value,
    ).toBe("2");
    await user.selectOptions(
      first.getByRole("combobox", { name: "What tilstandsrapport.pdf is about" }),
      "The common property (fællesarealer)",
    );
    await user.click(first.getByRole("button", { name: "Add to the home" }));
    await waitFor(() => {
      expect(reports.confirmed).toEqual([{ id: 4, home_id: 2, kind: "condition", part: "common" }]);
    });
    const second = within(screen.getByRole("article", { name: "andet.pdf" }));
    expect(second.getByText(/Page 1 names no home of your searches/)).toBeTruthy();
    expect(second.getByRole("button", { name: "Add to the home" })).toHaveProperty("disabled", true);
    await user.click(second.getByRole("button", { name: "Ignore it" }));
    await waitFor(() => {
      expect(reports.ignored).toEqual([5]);
    });
  });
});

describe("asking the agent for the reports", () => {
  it("opens the page of the agent, and an email in Danish to the shop that handles the sale", () => {
    fakeApi([search()]);
    const home = house(row(1));
    const listing = {
      ...home.listing,
      email: "salg@maegler.example",
      shop: "danbolig Prøveby",
      case_number: "1234567(123)",
    };
    render(
      <QueryClientProvider client={new QueryClient()}>
        <DocumentSection house={{ ...home, listing }} />
      </QueryClientProvider>,
    );
    expect(screen.getByRole("link", { name: "Get the reports" }).getAttribute("href")).toBe(listing.url);
    const mail = new URL(screen.getByRole("link", { name: "Write to the agent" }).getAttribute("href") ?? "");
    expect(mail.pathname).toBe("salg@maegler.example");
    expect(mail.searchParams.get("subject")).toContain(
      "Tilstandsrapport og elinstallationsrapport for Prøvevej 1",
    );
    expect(mail.searchParams.get("body")).toContain("(sag 1234567(123))");
    // The note names the shop that the email goes to, never the head office of the chain.
    expect(screen.getByText(/to danbolig Prøveby/)).toBeTruthy();
  });

  it("has no recipient when we know no address of the shop that sells the home", () => {
    fakeApi([search()]);
    render(
      <QueryClientProvider client={new QueryClient()}>
        <DocumentSection house={house(row(1))} />
      </QueryClientProvider>,
    );
    const mail = new URL(screen.getByRole("link", { name: "Write to the agent" }).getAttribute("href") ?? "");
    expect(mail.pathname).toBe("");
    expect(mail.searchParams.get("subject")).toContain("Tilstandsrapport og elinstallationsrapport");
    expect(screen.getByText(/we know no address of the shop that sells this home/)).toBeTruthy();
    expect(screen.getByText(/Boligradar sends nothing/)).toBeTruthy();
  });
});
