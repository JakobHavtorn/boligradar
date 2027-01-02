import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { App } from "./App";
import type { Row } from "./api";
import { fakeApi, group, row, search } from "./test/fakeApi";

function show(path: string) {
  window.history.replaceState(null, "", path);
  render(
    <QueryClientProvider client={new QueryClient()}>
      <App />
    </QueryClientProvider>,
  );
  return userEvent.setup();
}

describe("the choice of the user's own marks", () => {
  beforeEach(() => {
    localStorage.clear();
  });
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("chooses the favourites by keyboard, and the address holds the choice", async () => {
    const { tagged } = fakeApi([search()]);
    const user = show("/searches/1");
    await screen.findByText("3 homes");
    await user.keyboard("gf"); // the star on the first home
    await waitFor(() => {
      expect(tagged.homes[1]).toEqual([1]);
    });
    await user.keyboard("o"); // the key o moves the focus to the choice
    const choice = screen.getByRole("combobox", { name: "Show" });
    expect(document.activeElement).toBe(choice);
    await user.selectOptions(choice, "1"); // the favourite tag has id 1
    expect(window.location.search).toContain("mark=1");
    await screen.findByText("1 home");
    expect(screen.queryByText("Prøvevej 2")).toBeNull();
    await user.selectOptions(choice, "");
    expect(window.location.search).not.toContain("mark=");
    await screen.findByText("3 homes");
  });

  it("shows a hidden home with its limit, a gone home with its status, and a home outside the regions", async () => {
    const rows: Row[] = [
      row(1, { outside: "regions" }),
      row(2, { status: "gone" }),
      row(3, {
        failures: [{ field: "price", op: "<=", limit: 2_500_000, value: 3_250_000, is_least: false }],
      }),
    ];
    const { tagged } = fakeApi([search()], rows);
    tagged.tags.push({ id: 2, name: "Roof", colour: "grey", is_favourite: false, homes: 3 });
    tagged.homes = { 1: [2], 2: [2], 3: [2] };
    const user = show("/searches/1");
    await screen.findByText("2 homes"); // the gone home is no match, and no mark is chosen
    const choice = screen.getByRole("combobox", { name: "Show" });
    await user.selectOptions(choice, "2");
    await screen.findByText("3 homes"); // all three show, because the user chose them
    screen.getByText("Not in the regions of this search");
    screen.getByText("No longer for sale");
    screen.getByText(/which is .+ over your limit of/);
  });

  it("counts the favourites in the sidebar, and a press opens them", async () => {
    const { tagged } = fakeApi([search()]);
    const user = show("/searches/1");
    await screen.findByText("3 homes");
    await user.keyboard("gfjf"); // star the first two homes
    await waitFor(() => {
      expect(tagged.homes[2]).toEqual([1]);
    });
    const item = await screen.findByRole("button", { name: "Favourites (2)" });
    await user.click(item);
    expect(window.location.search).toContain("mark=1");
    await screen.findByText("2 homes");
    expect(screen.queryByText("Prøvevej 3")).toBeNull();
  });

  it("groups the table by tag, and sorts by tag", async () => {
    const api = fakeApi([search()]);
    api.grouping.groups = [group("0", { value: "Roof", rows: [row(1)] })];
    const user = show("/searches/1");
    await screen.findByText("3 homes");
    await user.keyboard("t"); // the table view
    await user.selectOptions(screen.getByRole("combobox", { name: "Group by" }), "tag");
    expect(api.grouped.at(-1)).toContain("by=tag");
    await screen.findByRole("heading", { name: "Roof" });
    await user.selectOptions(screen.getByRole("combobox", { name: "Sort" }), "tag");
    await waitFor(() => {
      expect(api.evaluated.at(-1)?.sort.field).toBe("tag");
    });
  });
});
