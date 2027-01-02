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

  it("opens on focus with the tags that the home does not have, most used first", async () => {
    const { tagged } = fakeApi([search()]);
    tagged.tags.push(
      { id: 2, name: "Garden", colour: "green", is_favourite: false, homes: 1 },
      { id: 3, name: "Rood", colour: "pink", is_favourite: false, homes: 3 },
      { id: 4, name: "View", colour: "blue", is_favourite: false, homes: 2 },
    );
    const user = show("/searches/1/homes/1");
    const field = await screen.findByRole("combobox", { name: "Add a tag to Prøvevej 1" });
    await user.click(field);
    const list = screen.getByRole("listbox", { name: "Matching tags" });
    expect(field.getAttribute("aria-expanded")).toBe("true");
    expect(
      within(list)
        .getAllByRole("option")
        .map((option) => option.textContent),
    ).toEqual(["Rood", "View", "Garden"]);
    expect(within(list).getByRole("option", { name: "Rood" }).querySelector(".own-tag-dot")?.className).toBe(
      "own-tag-dot pink",
    );
    expect(screen.getByText("3 tags match")).toBeTruthy(); // the live region tells the count
  });

  it("ranks the matches while typing, and bolds the matched letters", async () => {
    const { tagged } = fakeApi([search()]);
    tagged.tags.push(
      { id: 2, name: "Garden", colour: "green", is_favourite: false, homes: 1 },
      { id: 3, name: "Big garden", colour: "blue", is_favourite: false, homes: 2 },
      { id: 4, name: "Near the coast", colour: "pink", is_favourite: false, homes: 0 },
    );
    const user = show("/searches/1/homes/1");
    const field = await screen.findByRole("combobox", { name: "Add a tag to Prøvevej 1" });
    await user.type(field, "garden");
    const list = screen.getByRole("listbox", { name: "Matching tags" });
    // "Garden" starts with the text, so it stands above "Big garden", which a word starts with.
    expect(
      within(list)
        .getAllByRole("option")
        .map((option) => option.textContent),
    ).toEqual(["Garden", "Big garden"]);
    expect(within(list).getByRole("option", { name: "Garden" }).querySelector("b")?.textContent).toBe(
      "Garden",
    );
    expect(within(list).getByRole("option", { name: "Big garden" }).querySelector("b")?.textContent).toBe(
      "garden",
    );
    expect(screen.getByText("2 tags match")).toBeTruthy();
  });

  it("picks a tag with the pointer, forgiving one wrong letter", async () => {
    const { tagged } = fakeApi([search()]);
    tagged.tags.push({ id: 2, name: "Grød", colour: "purple", is_favourite: false, homes: 0 });
    const user = show("/searches/1/homes/1");
    const field = await screen.findByRole("combobox", { name: "Add a tag to Prøvevej 1" });
    await user.type(field, "grod"); // the tag has ø where the user typed o
    const list = screen.getByRole("listbox", { name: "Matching tags" });
    await user.click(within(list).getByRole("option", { name: "Grød" }));
    await waitFor(() => {
      expect(tagged.homes[1]).toEqual([2]);
    });
    expect(tagged.tags.map((tag) => tag.name)).toEqual(["Favourite", "Grød"]);
    expect(field).toHaveProperty("value", "");
  });

  it("Enter with no line chosen adds the typed text, as it always did", async () => {
    const { tagged } = fakeApi([search()]);
    tagged.tags.push({ id: 2, name: "Garden", colour: "green", is_favourite: false, homes: 0 });
    const user = show("/searches/1/homes/1");
    const field = await screen.findByRole("combobox", { name: "Add a tag to Prøvevej 1" });
    await user.type(field, "gsrden"); // "Garden" with one wrong letter, in the list
    const list = screen.getByRole("listbox", { name: "Matching tags" });
    const garden = within(list).getByRole("option", { name: "Garden" });
    // The matched tags first, and the making of a new one as the last line.
    expect(
      within(list)
        .getAllByRole("option")
        .map((option) => option.textContent),
    ).toEqual(["Garden", "Make the tag “gsrden”"]);
    expect([...garden.querySelectorAll("b")].map((bold) => bold.textContent)).toEqual(["G", "rden"]);
    await user.type(field, "{Enter}");
    // Enter takes no line, so it stores the typed text; the near miss stayed a choice, not the default.
    await waitFor(() => {
      expect(tagged.homes[1]).toEqual([3]);
    });
    expect(tagged.tags.map((tag) => tag.name)).toEqual(["Favourite", "Garden", "gsrden"]);
  });

  it("Enter takes the line that the arrows choose, and the list stays open for the next tag", async () => {
    const { tagged } = fakeApi([search()]);
    tagged.tags.push(
      { id: 2, name: "Garden", colour: "green", is_favourite: false, homes: 0 },
      { id: 3, name: "Rood", colour: "pink", is_favourite: false, homes: 0 },
    );
    const user = show("/searches/1/homes/1");
    const field = await screen.findByRole("combobox", { name: "Add a tag to Prøvevej 1" });
    await user.type(field, "gsrden{ArrowDown}");
    const garden = within(screen.getByRole("listbox", { name: "Matching tags" })).getByRole("option", {
      name: "Garden",
    });
    expect(field.getAttribute("aria-activedescendant")).toBe(garden.id);
    expect(garden.getAttribute("aria-selected")).toBe("true");
    await user.type(field, "{Enter}");
    await waitFor(() => {
      expect(tagged.homes[1]).toEqual([2]);
    });
    // No near-duplicate tag was made, the field is empty, and the list stays open for the next tag.
    expect(tagged.tags.map((tag) => tag.name)).toEqual(["Favourite", "Garden", "Rood"]);
    expect(field).toHaveProperty("value", "");
    const list = screen.getByRole("listbox", { name: "Matching tags" });
    expect(
      within(list)
        .getAllByRole("option")
        .map((option) => option.textContent),
    ).toEqual(["Rood"]);
  });

  it("Escape closes the list, a second Escape clears the field, and Tab changes nothing", async () => {
    const { tagged } = fakeApi([search()]);
    tagged.tags.push({ id: 2, name: "Garden", colour: "green", is_favourite: false, homes: 0 });
    const user = show("/searches/1/homes/1");
    const field = await screen.findByRole("combobox", { name: "Add a tag to Prøvevej 1" });
    await user.type(field, "gar");
    expect(screen.getByRole("listbox", { name: "Matching tags" })).toBeTruthy();
    await user.type(field, "{Tab}"); // Tab leaves the field, with the text and without a change
    expect(screen.queryByRole("listbox")).toBeNull();
    expect(field).toHaveProperty("value", "gar");
    expect(tagged.homes[1]).toBeUndefined();
    await user.click(field);
    expect(screen.getByRole("listbox", { name: "Matching tags" })).toBeTruthy(); // focus opens it again
    await user.type(field, "{Escape}");
    expect(screen.queryByRole("listbox")).toBeNull();
    expect(field.getAttribute("aria-expanded")).toBe("false");
    expect(field).toHaveProperty("value", "gar"); // the first Escape leaves the text
    await user.type(field, "{Escape}");
    expect(field).toHaveProperty("value", ""); // the second clears the field
    await user.type(field, "{Enter}");
    expect(tagged.homes[1]).toBeUndefined(); // nothing was added
  });

  it("keeps æ, ø and å as letters of their own", async () => {
    const { tagged } = fakeApi([search()]);
    tagged.tags.push({ id: 2, name: "Rød", colour: "purple", is_favourite: false, homes: 0 });
    const user = show("/searches/1/homes/1");
    const field = await screen.findByRole("combobox", { name: "Add a tag to Prøvevej 1" });
    await user.type(field, "rod"); // not "rød": another word, not the same with an accent off
    const list = screen.getByRole("listbox", { name: "Matching tags" });
    expect(within(list).queryByRole("option", { name: "Rød" })).toBeNull();
    expect(within(list).getByRole("option", { name: "Make the tag “rod”" })).toBeTruthy();
    expect(screen.getByText("0 tags match")).toBeTruthy();
    await user.clear(field);
    await user.type(field, "rød{Enter}");
    await waitFor(() => {
      expect(tagged.homes[1]).toEqual([2]);
    });
    expect(tagged.tags.map((tag) => tag.name)).toEqual(["Favourite", "Rød"]); // no near-duplicate was made
  });

  it("does not suggest the tags that the home already has, and does not duplicate them", async () => {
    const { tagged } = fakeApi([search()]);
    tagged.tags.push({ id: 2, name: "Garden", colour: "green", is_favourite: false, homes: 1 });
    tagged.homes[1] = [2];
    const user = show("/searches/1/homes/1");
    const field = await screen.findByRole("combobox", { name: "Add a tag to Prøvevej 1" });
    await user.click(field);
    expect(field.getAttribute("aria-expanded")).toBe("false"); // the home has every tag
    await user.type(field, "garden");
    expect(screen.queryByRole("listbox")).toBeNull();
    await user.type(field, "{Enter}");
    await waitFor(() => {
      expect(tagged.homes[1]).toEqual([2]);
    });
    expect(tagged.tags.map((tag) => tag.name)).toEqual(["Favourite", "Garden"]);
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
