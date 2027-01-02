import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";

import { App } from "./App";
import { formatDate } from "./format";
import { fakeApi, search, words } from "./test/fakeApi";

function show() {
  localStorage.setItem("boligradar:view", "table");
  const { unmount } = render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <App />
    </QueryClientProvider>,
  );
  return { user: userEvent.setup(), unmount };
}
const notice = () => screen.queryByRole("region", { name: "Keys" });

async function open(user: ReturnType<typeof userEvent.setup>) {
  await user.click(await screen.findByRole("button", { name: "Keys" }));
  const dialog = await screen.findByRole("dialog", { name: "Keys" });
  return within(await within(dialog).findByRole("region", { name: "Datafordeler" }));
}

it("leads from a refused key to the test, and goes away when the key works again", async () => {
  const { key, keyService, collection } = fakeApi([search()]);
  key.state = keyService.says = "refused";
  collection.register_problem = words("The address service refused the key.");
  const { user } = show();
  await screen.findByRole("button", { name: "Collect now" });
  expect((await screen.findByRole("alert")).textContent).toContain("Datafordeler does not accept your key.");
  // One message about one fault.
  expect(screen.queryByText("The address service refused the key.")).toBeNull();
  await user.click(screen.getByRole("button", { name: "Open Keys" }));
  await user.click(await screen.findByRole("button", { name: "Test" }));
  expect((await screen.findByRole("status")).textContent).toBe("Not accepted");
  keyService.says = "works";
  await user.click(screen.getByRole("button", { name: "Test" }));
  await waitFor(() => {
    expect(notice()).toBeNull();
  });
});

it("tells a service that is down from a bad key", async () => {
  const { keyService } = fakeApi([search()]);
  const { user } = show();
  const row = await open(user);
  keyService.says = "unknown";
  await user.click(row.getByRole("button", { name: "Test" }));
  expect((await row.findByRole("status")).textContent).toBe("The service does not answer now");
});

it("asks for a missing key until the user does not want it", async () => {
  fakeApi([search()]).key.state = "missing";
  const { user, unmount } = show();
  await user.click(await screen.findByRole("button", { name: "Do not ask for Datafordeler again" }));
  await waitFor(() => {
    expect(notice()).toBeNull();
  });
  unmount();
  const again = show();
  expect((await open(again.user)).getByText("Not set up")).toBeDefined();
  expect(notice()).toBeNull();
});

it("adds a key by keyboard and never shows more than its end", async () => {
  fakeApi([search()]).key.state = "missing";
  const { user } = show();
  const row = await open(user);
  expect(row.getByText("Create a user.")).toBeDefined();
  await user.type(row.getByLabelText("Key"), "secret-key-9876{Enter}");
  expect(await row.findByText("ends with 9876")).toBeDefined();
  expect(row.getByText("Works").className).toBe("key-state works");
  expect(document.body.innerHTML).not.toContain("secret-key");
});

it("shows the state of a key in its colour: green when it works, orange when it is refused", async () => {
  const { keyService } = fakeApi([search()]);
  const { user } = show();
  const row = await open(user);
  const heading = () => row.getByRole("heading");
  expect(within(heading()).getByText("Works").className).toBe("key-state works");
  keyService.says = "refused";
  await user.click(row.getByRole("button", { name: "Test" }));
  expect((await within(heading()).findByText("Not accepted")).className).toBe("key-state refused");
  const css = readFileSync(join(import.meta.dirname, "styles.css"), "utf8");
  expect(css).toMatch(/\.key-state\.works\s*\{[^}]*color:\s*var\(--leaf\)/);
});

it("keeps the old key while a new one does not work", async () => {
  const { keyService } = fakeApi([search()]);
  const { user } = show();
  const row = await open(user);
  keyService.says = "refused";
  await user.click(row.getByRole("button", { name: "Replace" }));
  await user.type(row.getByLabelText("Key"), "another-key-5555{Enter}");
  expect(await row.findByText(/A new key waits, which ends with 5555/)).toBeDefined();
  expect(row.getByText("ends with 1234")).toBeDefined();
  await user.click(row.getByRole("button", { name: "Keep the old one" }));
  await waitFor(() => {
    expect(row.queryByText(/A new key waits/)).toBeNull();
  });
});

it("removes a key only after a question", async () => {
  fakeApi([search()]);
  const { user } = show();
  const row = await open(user);
  const confirm = vi.spyOn(window, "confirm").mockReturnValueOnce(false).mockReturnValueOnce(true);
  await user.click(row.getByRole("button", { name: "Remove" }));
  expect(row.getByText("Works")).toBeDefined();
  await user.click(row.getByRole("button", { name: "Remove" }));
  expect(await row.findByText("Not set up")).toBeDefined();
  expect(confirm).toHaveBeenCalledTimes(2);
  confirm.mockRestore();
});

it("warns before a key ends", async () => {
  Object.assign(fakeApi([search()]).key, { is_ending: true, ends: "2026-07-01" });
  const { user } = show();
  expect((await screen.findByRole("alert")).textContent).toContain(`ends on ${formatDate("2026-07-01")}`);
  expect((await open(user)).getByText("Ends soon")).toBeDefined();
});

it("asks when a key was made, to know when it ends", async () => {
  Object.assign(fakeApi([search()]).key, { added: null, made: null, ends: null });
  const { user } = show();
  const row = await open(user);
  expect(row.getAllByText("not known")).toHaveLength(2);
  await user.type(row.getByLabelText("When was it made?"), "2025-03-01");
  await user.click(row.getByRole("button", { name: "Save" }));
  expect(await row.findByText(formatDate("2027-03-01"))).toBeDefined();
});

it.each(["works", "unknown"] as const)("says nothing about a key in the state %s", async (state) => {
  const { key, collection } = fakeApi([search()]);
  key.state = state;
  collection.register_problem = words("The address service did not answer.");
  show();
  expect(await screen.findByText("The address service did not answer.")).toBeDefined();
  expect(notice()).toBeNull();
});
