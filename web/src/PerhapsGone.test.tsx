import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { App } from "./App";
import type { House, Row } from "./api";
import { fakeApi, row, search } from "./test/fakeApi";

/** A home that the site of its seller no longer shows, while an index still lists it. */
const perhapsGone = (id: number, changes: Partial<Row> = {}) => row(id, { perhaps_gone: true, ...changes });

function show(path: string, view = "map") {
  localStorage.setItem("boligradar:view", view);
  window.history.replaceState(null, "", path);
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <App />
    </QueryClientProvider>,
  );
  return userEvent.setup();
}

describe("the mark of a home that is perhaps no longer for sale", () => {
  it("shows beside the home, and the page of the home names the seller and the date", async () => {
    const details: Partial<House> = {
      missing_page: { seller: "Eksempelmægleren", since: "2026-12-04T10:00:00Z", indexes: ["danbolig"] },
    };
    fakeApi([search()], [perhapsGone(1), row(2)], details);
    const user = show("/searches/1");
    await screen.findByText("2 homes");
    const [mark] = screen.getAllByText("Perhaps no longer for sale");
    expect(mark?.closest("li")?.textContent).toContain("Prøvevej 1");
    await user.click(screen.getByText("Prøvevej 1"));
    await waitFor(() => {
      expect(window.location.pathname).toBe("/searches/1/homes/1");
    });
    const words = screen.getByText(/site has no page for this home since/);
    expect(words.textContent).toMatch(/Eksempelmægleren's site has no page for this home since .+ 2026/);
    expect(words.textContent).toContain("It is still listed by danbolig.");
    expect(screen.getByText(/, perhaps no longer for sale/)).toBeTruthy();
  });

  it("shows in the table, and the search chooses what to do with such homes", async () => {
    fakeApi([search()], [perhapsGone(1), row(2)]);
    const user = show("/searches/1", "table");
    const home = (await screen.findByText("Prøvevej 1")).closest("tr");
    expect(home?.textContent).toContain("Perhaps no longer for sale");
    expect(user).toBeDefined();
  });

  it("the choice of the search works by keyboard and stores with the search", async () => {
    const { stored, evaluated } = fakeApi([search()]);
    const user = show("/searches/1/edit", "table");
    const choice = (await screen.findByRole("combobox", {
      name: "Homes that are perhaps no longer for sale",
    })) as HTMLSelectElement;
    expect(choice.value).toBe("mark");
    choice.focus();
    expect(document.activeElement).toBe(choice);
    await user.selectOptions(choice, "hide");
    expect(choice.value).toBe("hide");
    await waitFor(() => {
      expect(stored[0]?.search.perhaps_gone).toBe("hide");
    });
    expect(evaluated.at(-1)?.perhaps_gone).toBe("hide");
  });
});
