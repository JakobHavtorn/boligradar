import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";

import { Dialog } from "./Dialog";

const INSIDE = { clientX: 150, clientY: 150 };
const OUTSIDE = { clientX: 20, clientY: 150 };

function show() {
  const onClose = vi.fn();
  render(
    <Dialog aria-label="Window" onClose={onClose}>
      <p>Text</p>
    </Dialog>,
  );
  const dialog = screen.getByRole("dialog");
  dialog.getBoundingClientRect = () => new DOMRect(100, 100, 200, 200);
  return { dialog, onClose };
}

it("closes with a click outside it", () => {
  const { dialog, onClose } = show();
  fireEvent.mouseDown(dialog, OUTSIDE);
  fireEvent.click(dialog, OUTSIDE);
  expect(onClose).toHaveBeenCalledOnce();
});

it("stays open with a click on its edge or on its content", () => {
  const { dialog, onClose } = show();
  for (const place of [dialog, screen.getByText("Text")]) {
    fireEvent.mouseDown(place, INSIDE);
    fireEvent.click(place, INSIDE);
  }
  expect(onClose).not.toHaveBeenCalled();
});

it("stays open when a drag starts inside it and ends outside", () => {
  const { dialog, onClose } = show();
  fireEvent.mouseDown(screen.getByText("Text"), INSIDE);
  fireEvent.click(dialog, OUTSIDE);
  expect(onClose).not.toHaveBeenCalled();
});
