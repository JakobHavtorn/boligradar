import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";

import type { Field } from "../api";
import { words } from "../test/fakeApi";
import { FieldPicker } from "./FieldPicker";

/** An invented field for the picker, with its help in raw sentences. */
const field = (key: string, label: string, changes: Partial<Field> = {}): Field => ({
  key,
  label: words(label),
  kind: "number",
  group: "home",
  unit: "m²",
  step: 5,
  low: 0,
  high: 300,
  is_estimate: false,
  needs: [],
  options: [],
  operators: ["<=", ">=", "="],
  is_whole: false,
  compared_with: null,
  note: { key: "empty", values: [] },
  help: [words(`The ${label} of the home`), words("The listing states it.")],
  only_in_text: false,
  is_of_one_type: false,
  accuracy: [],
  is_uncertain: false,
  ...changes,
});

const FIELDS = new Map(
  [
    field("living_area", "Living area"),
    field("rooms", "Rooms"),
    field("price", "Price", { group: "costs", unit: "kr." }),
    field("monthly_cost", "Monthly cost", {
      group: "costs",
      unit: "kr./month",
      is_estimate: true,
      needs: ["price"],
      help: [
        words("What the home costs each month"),
        words("Boligradar calculates it."),
        words("It is an estimate."),
      ],
    }),
    field("road_noise", "Road noise", {
      group: "location",
      unit: "dB",
      help: [words("How much noise the road makes"), words("From the noise map.")],
    }),
  ].map((one) => [one.key, one]),
);

type Count = { known: number; of: number; notApplicable: number };

/** Shows the picker of a limit, with the homes that each field is known for. */
function show(added: string[] = [], counts: Record<string, Count> = {}) {
  const onAdd = vi.fn();
  const user = userEvent.setup();
  render(
    <FieldPicker
      label="Add a limit"
      fields={FIELDS}
      added={added}
      known={(key) => counts[key]}
      onAdd={onAdd}
    />,
  );
  return { onAdd, user };
}

const open = async (user: ReturnType<typeof userEvent.setup>) => {
  await user.click(screen.getByRole("button", { name: "Add a limit…" }));
  return await screen.findByRole("combobox", { name: "Add a limit" });
};

const names = () =>
  within(screen.getByRole("listbox"))
    .getAllByRole("option")
    .map((option) => option.querySelector("b")?.textContent);

it("opens from the button, which takes no more room than a menu", async () => {
  const { user } = show();
  expect(screen.queryByRole("listbox")).toBeNull();
  expect(screen.getByRole("button", { name: "Add a limit…" }).textContent).toBe("Add a limit…");
  const box = await open(user);
  const groups = within(screen.getByRole("listbox")).getAllByRole("group");
  expect(groups.map((one) => one.getAttribute("aria-label"))).toEqual(["Home", "Costs", "Location"]);
  expect(names()).toEqual(["Living area", "Rooms", "Monthly cost", "Price", "Road noise"]);
  expect(box.getAttribute("aria-activedescendant")).toBeTruthy();
});

it("narrows the list by the name and by words of the help, and offers no added field", async () => {
  const { user } = show(["price"]);
  const box = await open(user);
  expect(names()).toEqual(["Living area", "Rooms", "Monthly cost", "Road noise"]);
  await user.type(box, "road");
  expect(names()).toEqual(["Road noise"]);
  await user.clear(box);
  await user.type(box, "noise the road");
  expect(names()).toEqual(["Road noise"]);
  await user.clear(box);
  await user.type(box, "no such field");
  expect(screen.getByText("Nothing matches.")).toBeTruthy();
  expect(box.getAttribute("aria-activedescendant")).toBeNull();
});

it("moves with the arrows, adds with Enter, and closes with Escape", async () => {
  const { onAdd, user } = show();
  const button = screen.getByRole("button", { name: "Add a limit…" });
  const box = await open(user);
  await user.type(box, "{ArrowDown}");
  expect(screen.getByRole("option", { name: /^Rooms/ }).getAttribute("aria-selected")).toBe("true");
  expect(screen.getByRole("option", { name: /^Living area/ }).getAttribute("aria-selected")).toBe("false");
  await user.type(box, "{ArrowUp}{ArrowUp}");
  expect(screen.getByRole("option", { name: /^Living area/ }).getAttribute("aria-selected")).toBe("true");
  await user.type(box, "{Enter}");
  expect(onAdd).toHaveBeenCalledWith(expect.objectContaining({ key: "living_area" }));
  expect(screen.queryByRole("listbox")).toBeNull();
  await user.click(button);
  await user.type(await screen.findByRole("combobox", { name: "Add a limit" }), "monthly{Enter}");
  expect(onAdd).toHaveBeenCalledWith(expect.objectContaining({ key: "monthly_cost" }));
  expect(screen.queryByRole("listbox")).toBeNull();
  await user.click(button);
  await user.type(await screen.findByRole("combobox", { name: "Add a limit" }), "{Escape}");
  expect(screen.queryByRole("listbox")).toBeNull();
  expect(document.activeElement).toBe(button);
});

it("shows the help of the marked field without a click, and its known homes", async () => {
  const { user } = show([], {
    living_area: { known: 2, of: 3, notApplicable: 1 },
    road_noise: { known: 1, of: 1, notApplicable: 0 },
  });
  const box = await open(user);
  const area = screen.getByRole("option", { name: /^Living area/ });
  expect(area.textContent).toContain("2/3");
  expect(area.textContent).toContain("The Living area of the home");
  expect(area.getAttribute("aria-label")).toBe(
    "Living area. The Living area of the home. Known for 2 of 3 homes.",
  );
  // The rest of the help follows what the arrows mark, without a click.
  const details = () => screen.getByRole("option", { name: /^Road noise/ });
  await user.type(box, "{ArrowDown}{ArrowDown}{ArrowDown}{ArrowDown}");
  expect(details().textContent).toContain("How much noise the road makes");
  expect(screen.getByText("From the noise map.")).toBeTruthy();
  // And what the mouse hovers, in the same place.
  await user.hover(screen.getByRole("option", { name: /^Living area/ }));
  expect(screen.getByText("The listing states it. Does not apply to 1 home.")).toBeTruthy();
});

it("names the fields that a calculated value needs", async () => {
  const { user } = show(["price"]);
  const box = await open(user);
  await user.type(box, "monthly");
  expect(screen.getByText("Boligradar calculates it. It is an estimate. It needs Price.")).toBeTruthy();
});
