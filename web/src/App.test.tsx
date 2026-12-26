import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { Home } from "./api";
import { App } from "./App";

const home = (id: number, changes: Partial<Home> = {}): Home => ({
  id,
  street: `Prøvevej ${id}`,
  postcode: "8000",
  city: "Aarhus C",
  home_type: "house",
  price: 3_250_000,
  living_area: 142,
  rooms: 5,
  ...changes,
});
const HOMES = [home(1), home(2, { rooms: null }), home(3)];

function show(homes = HOMES) {
  vi.stubGlobal("fetch", (path: string) => {
    const id = /\/api\/homes\/(\d+)/.exec(path)?.[1];
    const body = id ? homes.find((one) => one.id === Number(id)) : homes;
    return Promise.resolve(
      Response.json(body ?? { detail: "There is no such home." }, { status: body ? 200 : 404 }),
    );
  });
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <App />
    </QueryClientProvider>,
  );
}
const focusedRow = () => document.activeElement?.querySelector("b")?.textContent;

describe("the list of homes", () => {
  beforeEach(async () => {
    show();
    await screen.findByText("3 homes");
  });

  it("shows the basic fields in Danish number format", () => {
    const row = screen.getByText("Prøvevej 1").closest("tr");
    expect(row?.textContent).toContain("3.250.000 kr.");
    expect(row?.textContent).toContain("142 m²");
  });

  it("says that a missing value is not stated", () => {
    expect(screen.getAllByText("not stated")).toHaveLength(1);
  });

  it("works by keyboard, and comes back to the same home", async () => {
    const user = userEvent.setup();
    await user.keyboard("g");
    expect(focusedRow()).toBe("Prøvevej 1");
    await user.keyboard("{ArrowDown}j{ArrowDown}");
    expect(focusedRow()).toBe("Prøvevej 3");
    await user.keyboard("k{Enter}");
    expect((await screen.findByRole("heading", { level: 1 })).textContent).toBe("Prøvevej 2");
    expect(window.location.pathname).toBe("/homes/2");
    await user.keyboard("{Escape}");
    expect(focusedRow()).toBe("Prøvevej 2");
  });

  it("lists the shortcuts", async () => {
    await userEvent.keyboard("?");
    expect(screen.getByRole("dialog").textContent).toContain("Move through the homes");
  });
});

it("says so when there are no homes", async () => {
  show([]);
  expect(await screen.findByText("There are no homes yet.")).toBeTruthy();
});

it("says so when a home does not exist", async () => {
  window.history.replaceState(null, "", "/homes/99");
  show();
  expect((await screen.findByRole("alert")).textContent).toContain("There is no such home.");
});
