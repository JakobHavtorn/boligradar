import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it } from "vitest";

import { App } from "./App";
import { fakeApi, search } from "./test/fakeApi";

function show() {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <App />
    </QueryClientProvider>,
  );
  return userEvent.setup();
}

it("names the account before the user allows it", async () => {
  const { model } = fakeApi([search()]);
  const user = show();
  await user.click(await screen.findByRole("button", { name: "Model" }));
  const dialog = within(screen.getByRole("dialog"));
  expect(await dialog.findByText("ea@example.com")).toBeTruthy();
  await user.click(dialog.getByRole("button", { name: "Allow this account, and switch the model on" }));
  expect(await dialog.findByRole("status")).toHaveProperty("textContent", "The model is on.");
  expect(model.is_on).toBe(true);
  await user.click(dialog.getByRole("button", { name: "Switch the model off" }));
  expect(await dialog.findByRole("button", { name: /^Allow/ })).toBeTruthy();
});

it("says why there is no model", async () => {
  const { model } = fakeApi([search()]);
  Object.assign(model, { account: null, problem: "The program claude is not on this computer." });
  const user = show();
  await user.click(await screen.findByRole("button", { name: "Model" }));
  const dialog = within(screen.getByRole("dialog"));
  expect((await dialog.findByRole("alert")).textContent).toContain("not on this computer");
  expect(dialog.queryByRole("button", { name: /model/ })).toBeNull();
});
