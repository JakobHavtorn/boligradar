import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { App } from "./App";
import { withTag } from "./tags";
import { fakeApi, search } from "./test/fakeApi";

function show(path: string) {
  window.history.replaceState(null, "", path);
  render(
    <QueryClientProvider client={new QueryClient()}>
      <App />
    </QueryClientProvider>,
  );
  return userEvent.setup();
}

describe("favourites and tags", () => {
  beforeEach(() => {
    localStorage.clear();
  });
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("stars a home by keyboard in the list and on its page", async () => {
    const { tagged } = fakeApi([search()]);
    const user = show("/searches/1");
    await screen.findByText("3 homes");
    await user.keyboard("gf");
    await waitFor(() => {
      expect(tagged.homes[1]).toEqual([1]);
    });
    const star = screen.getByRole("button", { name: "Take the star from Prøvevej 1 (f)" });
    expect(star.getAttribute("aria-pressed")).toBe("true");
    await user.keyboard("{Enter}");
    await screen.findByRole("heading", { level: 1, name: "Prøvevej 1" });
    const button = await screen.findByRole("button", { name: "Favourite" });
    await waitFor(() => {
      expect(button.getAttribute("aria-pressed")).toBe("true");
    });
    await user.keyboard("f");
    await waitFor(() => {
      expect(tagged.homes[1]).toEqual([]);
    });
    expect(button.getAttribute("aria-pressed")).toBe("false");
  });

  it("adds a new tag and an old one on the page of a home, and takes one away", async () => {
    const { tagged } = fakeApi([search()]);
    tagged.tags.push({ id: 2, name: "Garden", colour: "green", is_favourite: false, homes: 0 });
    const user = show("/searches/1/homes/1");
    const field = await screen.findByRole("combobox", { name: "Add a tag to Prøvevej 1" });
    await user.type(field, "Roof{Enter}");
    await user.type(field, "garden{Enter}");
    const row = screen.getByRole("group", { name: "Tags of Prøvevej 1" });
    await waitFor(() => {
      expect(tagged.homes[1]).toEqual([3, 2]);
    });
    expect(tagged.tags.map((tag) => tag.name)).toEqual(["Favourite", "Garden", "Roof"]);
    expect(within(row).getByText("Roof").className).toBe("own-tag grey");
    expect(field).toHaveProperty("value", "");
    await user.click(within(row).getByRole("button", { name: "Take the tag Roof away" }));
    await waitFor(() => {
      expect(tagged.homes[1]).toEqual([2]);
    });
  });

  it("renames, recolours and deletes a tag, but never the favourite", async () => {
    vi.spyOn(window, "confirm").mockReturnValue(true);
    const { tagged } = fakeApi([search()]);
    tagged.tags.push({ id: 2, name: "Roof", colour: "grey", is_favourite: false, homes: 3 });
    const user = show("/searches/1/homes/1");
    await user.click(await screen.findByRole("button", { name: "Edit tags" }));
    const dialog = within(screen.getByRole("dialog", { name: "Tags" }));
    expect(dialog.queryByDisplayValue("Favourite")).toBeNull();
    const name = dialog.getByRole("textbox", { name: "Name of the tag Roof" });
    await user.clear(name);
    await user.type(name, "Loft{Enter}");
    await waitFor(() => {
      expect(tagged.tags[1]?.name).toBe("Loft");
    });
    await user.selectOptions(dialog.getByRole("combobox", { name: "Colour of the tag Loft" }), "Pink");
    await waitFor(() => {
      expect(tagged.tags[1]?.colour).toBe("pink");
    });
    await user.click(dialog.getByRole("button", { name: "Delete the tag Loft" }));
    expect(window.confirm).toHaveBeenCalledWith('Delete the tag "Loft"? 3 homes have it.');
    await waitFor(() => {
      expect(tagged.tags.map((tag) => tag.name)).toEqual(["Favourite"]);
    });
  });
});

describe("withTag", () => {
  const tags = {
    tags: [{ id: 1, name: "Favourite", colour: "teal" as const, is_favourite: true, homes: 1 }],
    homes: { 4: [1] },
  };

  it("counts each home once, and leaves out a home without tags", () => {
    expect(withTag(tags, 4, 1, true)).toEqual(tags);
    expect(withTag(tags, 4, 1, false)).toEqual({ tags: [{ ...tags.tags[0], homes: 0 }], homes: {} });
    expect(withTag(tags, 5, 1, true).homes).toEqual({ 4: [1], 5: [1] });
  });
});
