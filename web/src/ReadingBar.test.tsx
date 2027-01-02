import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";

import { ReadingBar } from "./ReadingBar";
import { fakeApi, search, words } from "./test/fakeApi";

function show(changes: Partial<ReturnType<typeof fakeApi>["autoReading"]>, isOn = true, isModelOn = true) {
  const { model, autoReading } = fakeApi([search()]);
  model.is_on = isModelOn;
  Object.assign(autoReading, changes);
  const onChange = vi.fn();
  render(
    <QueryClientProvider client={new QueryClient()}>
      <ReadingBar id={1} search={search({ reads_texts: isOn })} onChange={onChange} />
    </QueryClientProvider>,
  );
  return onChange;
}

it("switches on for one search, and says how many homes wait", async () => {
  const onChange = show({ waiting: 12, read_today: 3 }, false);
  expect((await screen.findByRole("status")).textContent).toBe(
    "12 homes wait, 3 read today, at most 50 today",
  );
  await userEvent.click(screen.getByRole("checkbox"));
  expect(onChange).toHaveBeenCalledWith(expect.objectContaining({ reads_texts: true }));
});

it("says why it stops", async () => {
  show({ waiting: 1, read_today: 50, problem: words("The limit of the subscription is reached.") });
  expect((await screen.findByRole("status")).textContent).toContain("1 home waits");
  expect(screen.getByRole("status").textContent).toContain("It continues tomorrow");
  expect(screen.getByRole("alert").textContent).toContain("The limit of the subscription");
});

it("reads more today when the user allows it at the limit", async () => {
  show({ waiting: 9, read_today: 50 });
  await userEvent.click(await screen.findByRole("button", { name: "Read 50 more today" }));
  await waitFor(() => {
    expect(screen.getByRole("status").textContent).toBe("9 homes wait, 50 read today, at most 100 today");
  });
  expect(screen.queryByRole("button", { name: /more today/ })).toBeNull();
});

it("does not say that all are read when one failed", async () => {
  show({ skipped: 1 });
  expect((await screen.findByRole("status")).textContent).toContain("No home waits");
  expect(screen.getByText(/1 home is not read, because it failed or you\s+stopped it/)).toBeTruthy();
  expect(screen.getAllByRole("button", { name: "Try now" })).toHaveLength(1);
});

it("is not there while the model is off", async () => {
  show({}, true, false);
  await new Promise((resolve) => setTimeout(resolve, 50));
  expect(screen.queryByRole("checkbox")).toBeNull();
});
