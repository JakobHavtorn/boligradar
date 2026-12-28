import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it } from "vitest";

import { PhotoSection } from "./PhotoSection";
import { house, row } from "./test/fakeApi";

const photo = (name: string, caption: string | null = null) => ({
  url: `https://agent.example/${name}`,
  caption,
  is_floor_plan: name === "plan",
});
const show = (...photos: ReturnType<typeof photo>[]) =>
  render(<PhotoSection house={{ ...house(row(1)), photos }} />);

it("opens a photo, and the arrow keys show the others", async () => {
  show(photo("one", "Køkken"), photo("two"), photo("plan"));
  expect(screen.getByRole("img", { name: "Floor plan 3" }).getAttribute("loading")).toBe("lazy");
  await userEvent.click(screen.getByRole("button", { name: "Køkken" }));
  const large = within(screen.getByRole("dialog"));
  expect(large.getByRole("status").textContent).toBe("1 of 3, Køkken");
  await userEvent.keyboard("{ArrowLeft}");
  expect(large.getByRole("img", { name: "Floor plan 3" })).toBeDefined();
  await userEvent.click(large.getByRole("button", { name: "Next photo" }));
  expect(large.getByRole("status").textContent).toBe("1 of 3, Køkken");
});

it("leaves out what does not load, and says so when nothing does", () => {
  show(photo("one"), photo("two"));
  fireEvent.error(screen.getByRole("img", { name: "Photo 1" }));
  expect(screen.getAllByRole("img")).toHaveLength(1);
  fireEvent.error(screen.getByRole("img"));
  expect(screen.getByText(/did not give the photos/)).toBeDefined();
});

it("shows nothing for a listing without photos", () => {
  const { container } = show();
  expect(container.innerHTML).toBe("");
});
