import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";

import { App } from "./App";
import type { Backup } from "./backup";
import { formatMoment } from "./format";
import { fakeApi, search, words } from "./test/fakeApi";

const MADE = "2026-06-01T12:00:00Z";

function show(changes: Partial<Backup>) {
  localStorage.setItem("boligradar:view", "table");
  Object.assign(fakeApi([search()]).backup, changes);
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <App />
    </QueryClientProvider>,
  );
}
const notice = () => screen.queryByRole("region", { name: "Backup" });

it("says when the last backup was made, and warns about nothing", async () => {
  show({});
  expect(await screen.findByText(`Last backup: ${formatMoment(MADE)}`)).toBeDefined();
  expect(notice()).toBeNull();
});

it("says that there is no backup yet, without a warning", async () => {
  show({ last_made: null });
  expect(await screen.findByText("No backup yet")).toBeDefined();
  expect(notice()).toBeNull();
});

it("warns when changes of more than a week have no backup", async () => {
  show({ is_late: true, problem: words("The disk is nearly full.") });
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe(`Your data has no new backup. The last one is from ${formatMoment(MADE)}.`);
  expect(screen.getByText("The disk is nearly full.")).toBeDefined();
});

it("warns about the second folder when only that one is behind", async () => {
  show({ has_second: true, second_is_late: true, second_problem: words("The second folder is not there.") });
  expect((await screen.findByRole("alert")).textContent).toBe(
    "The second folder has no new backup. There is none yet.",
  );
  expect(screen.getByText("The second folder is not there.")).toBeDefined();
  expect(screen.getByText(/and none in the second folder/)).toBeDefined();
});
