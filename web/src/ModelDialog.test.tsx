import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it } from "vitest";

import { App } from "./App";
import { fakeApi, search, words } from "./test/fakeApi";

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
  expect(await dialog.findByRole("radio", { name: /^ea@example.com/ })).toBeTruthy();
  await user.click(dialog.getByRole("button", { name: "Allow this account, and switch the model on" }));
  expect(await dialog.findByText("The model is on, with ea@example.com.")).toBeTruthy();
  expect(model.is_on).toBe(true);
  await user.click(dialog.getByRole("button", { name: "Switch the model off" }));
  expect(await dialog.findByRole("button", { name: /^Allow/ })).toBeTruthy();
});

it("changes to another account and its models by keyboard", async () => {
  const { model } = fakeApi([search()]);
  model.is_on = true;
  const user = show();
  await user.click(await screen.findByRole("button", { name: "Model" }));
  const dialog = within(screen.getByRole("dialog"));
  const present = await dialog.findByRole("radio", { name: /ea@example.com/ });
  expect(dialog.queryByRole("button", { name: /^Allow/ })).toBeNull();
  present.focus();
  await user.keyboard("{ArrowDown}");
  const allow = dialog.getByRole("button", { name: "Allow this account, and use it" });
  expect(allow).toHaveProperty("disabled", true);
  await user.selectOptions(dialog.getByLabelText("Reads homes"), "home/a");
  await user.selectOptions(dialog.getByLabelText("Answers questions"), "home/b");
  await user.click(allow);
  expect(await dialog.findByText("The model is on, with bo@example.com.")).toBeTruthy();
  expect(model).toMatchObject({ sign_in: "opencode:home", reading: "home/a", assistant: "home/b" });
});

it("says why there is no model", async () => {
  const { model, accounts } = fakeApi([search()]);
  accounts.length = 0;
  Object.assign(model, { account: null, problem: words("The program claude is not on this computer.") });
  const user = show();
  await user.click(await screen.findByRole("button", { name: "Model" }));
  const dialog = within(screen.getByRole("dialog"));
  expect((await dialog.findByRole("alert")).textContent).toContain("not on this computer");
  expect(dialog.queryByRole("button", { name: /model/ })).toBeNull();
});

it("lets the model read more homes once the limit of today is reached", async () => {
  const { model, autoReading } = fakeApi([search()]);
  model.is_on = true;
  Object.assign(autoReading, { waiting: 6, read_today: 50, limit: 50, per_day: 50 });
  const user = show();
  await user.click(await screen.findByRole("button", { name: "Model" }));
  const dialog = within(screen.getByRole("dialog"));
  await user.click(await dialog.findByRole("button", { name: "Read 50 more today" }));
  expect(await dialog.findByText("50 of 100 homes read, 6 wait")).toBeTruthy();
  expect(dialog.queryByRole("button", { name: "Read 50 more today" })).toBeNull();
});

it("offers how many homes the model reads at once, by keyboard", async () => {
  const { model, autoReading } = fakeApi([search()]);
  model.is_on = true;
  const user = show();
  await user.click(await screen.findByRole("button", { name: "Model" }));
  const dialog = within(screen.getByRole("dialog"));
  const field = dialog.getByRole("spinbutton", { name: "homes at once" });
  expect(field).toHaveProperty("value", "3");
  await user.clear(field);
  await user.keyboard("7");
  await user.tab(); // leaving the field sends the number
  await waitFor(() => expect(autoReading.at_once).toBe(7));
});

it("changes how many homes the model reads each day by keyboard, and says the new cap at once", async () => {
  const { model, autoReading } = fakeApi([search()]);
  model.is_on = true;
  Object.assign(autoReading, { waiting: 6, read_today: 50, limit: 50, per_day: 50 });
  const user = show();
  await user.click(await screen.findByRole("button", { name: "Model" }));
  const dialog = within(screen.getByRole("dialog"));
  const field = await dialog.findByRole("textbox", { name: "Homes a day" });
  field.focus();
  await user.keyboard("{ArrowUp}");
  expect((field as HTMLInputElement).value).toBe("51");
  expect(await dialog.findByText("50 of 51 homes read, 6 wait")).toBeTruthy();
  await user.keyboard("{ArrowDown}");
  expect(await dialog.findByText("50 of 50 homes read, 6 wait")).toBeTruthy();
  expect(autoReading.per_day).toBe(50);
});
