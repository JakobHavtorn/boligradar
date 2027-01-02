import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { expect, it, vi } from "vitest";

import { NumberField } from "./NumberField";

const changed = vi.fn();

function Example({ start }: { start: number | null }) {
  const [value, setValue] = useState(start);
  return (
    <NumberField
      label="Price"
      value={value}
      unit="kr."
      step={50_000}
      emptyText="No limit"
      startAt={8_000_000}
      onChange={(next) => {
        changed(next);
        setValue(next);
      }}
    />
  );
}

function start(value: number | null) {
  changed.mockClear();
  render(<Example start={value} />);
  const field = screen.getByRole<HTMLInputElement>("textbox", { name: "Price" });
  field.focus();
  return { field, user: userEvent.setup() };
}

it("steps with the arrow keys, ten times as far with Shift", async () => {
  const { field, user } = start(1_000_000);
  await user.keyboard("{ArrowUp}{Shift>}{ArrowUp}{/Shift}{ArrowDown}");
  expect(field.value).toBe("1.500.000");
});

it("starts at the end of the range when it is empty", async () => {
  const { field, user } = start(null);
  await user.keyboard("{ArrowDown}");
  expect(field.value).toBe("8.000.000");
});

it("becomes empty again", async () => {
  const { user } = start(1_000_000);
  await user.keyboard("{Backspace}{Enter}");
  expect(changed).toHaveBeenLastCalledWith(null);
});

it("ignores text that is not a number, and shows the old value", async () => {
  const { field, user } = start(1_000_000);
  await user.keyboard("abc");
  expect(field.getAttribute("aria-invalid")).toBe("true");
  await user.tab();
  expect(field.value).toBe("1.000.000");
  expect(changed).not.toHaveBeenCalled();
});

it("takes the typed value back on Escape", async () => {
  const { field, user } = start(1_000_000);
  await user.keyboard("2{Escape}{Enter}");
  expect(field.value).toBe("1.000.000");
  expect(changed).not.toHaveBeenCalled();
});

it("stops at the highest number that makes sense", async () => {
  changed.mockClear();
  render(
    <NumberField label="Homes a day" value={50} unit="" step={10} most={60} least={0} onChange={changed} />,
  );
  const field = screen.getByRole<HTMLInputElement>("textbox", { name: "Homes a day" });
  field.focus();
  const user = userEvent.setup();
  await user.keyboard("{ArrowUp}{ArrowUp}");
  expect(changed).toHaveBeenLastCalledWith(60);
  await user.keyboard("999");
  expect(field.getAttribute("aria-invalid")).toBe("true");
  await user.keyboard("{Enter}");
  expect(field.value).toBe("50"); // The old value stays.
  expect(changed).toHaveBeenLastCalledWith(60);
});
