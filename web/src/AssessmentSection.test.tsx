import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { App } from "./App";
import type { Assessment } from "./api";
import { newestRating } from "./assessments";
import { fakeApi, row, search } from "./test/fakeApi";

const said = (id: string, person: string, rating: number | null, text = ""): Assessment => ({
  id,
  person,
  rating,
  text,
  written: "2026-01-02T10:00:00Z",
  changed: null,
});

async function open(assessments: Assessment[] = []) {
  fakeApi([search()], [row(1)], { assessments });
  window.history.replaceState(null, "", "/searches/1/homes/1");
  render(
    <QueryClientProvider client={new QueryClient()}>
      <App />
    </QueryClientProvider>,
  );
  return within(await screen.findByRole("region", { name: "Assessment" }));
}

describe("assessments", () => {
  beforeEach(() => {
    localStorage.clear();
  });
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("adds one with a name, and remembers the name", async () => {
    const user = userEvent.setup();
    const own = await open();
    const add = own.getByRole("button", { name: "Add assessment" });
    await user.type(own.getByRole("textbox", { name: "What do you think?" }), "Bright rooms");
    expect(add).toHaveProperty("disabled", true); // Nobody signs it yet.
    await user.type(own.getByRole("combobox", { name: "Your name" }), "Ea");
    await user.click(own.getByRole("radio", { name: "Yes" }));
    expect(own.queryAllByRole("article")).toHaveLength(0); // A choice does not send the form.
    await user.click(add);
    const written = await own.findByRole("article");
    expect(written.textContent).toContain("EaYes2 Jan 2026");
    expect(written.textContent).toContain("Bright rooms");
    expect(own.getByRole("combobox", { name: "Your name" })).toHaveProperty("value", "Ea");
    expect(own.getByRole("textbox", { name: "What do you think?" })).toHaveProperty("value", "");
  });

  it("keeps several by one person, and changes or removes one of them", async () => {
    const user = userEvent.setup();
    vi.spyOn(window, "confirm").mockReturnValue(true);
    const own = await open([said("b", "Ea", 0, "Too dark"), said("a", "Ea", 2, "Bright")]);
    expect(own.getAllByRole("article")).toHaveLength(2);
    await user.click(own.getAllByRole("button", { name: /^Change the assessment by Ea/ })[0] as HTMLElement);
    const text = own.getAllByRole("textbox", { name: "What do you think?" })[0] as HTMLElement;
    await user.clear(text);
    await user.type(text, "Dark in winter");
    await user.click(own.getByRole("button", { name: "Save" }));
    await own.findByText("Dark in winter");
    await user.click(own.getAllByRole("button", { name: /^Remove the assessment by Ea/ })[1] as HTMLElement);
    await waitFor(() => {
      expect(own.queryByText("Bright")).toBeNull();
    });
  });

  it("counts the newest rating of a person, also when a later text has none", () => {
    const all = [said("c", "Ea", null, "Call them"), said("b", "Ea", 0), said("a", "Ea", 2)];
    expect(newestRating(all, "Ea")).toBe(0);
    expect(newestRating(all, "Bo")).toBeNull();
  });
});
