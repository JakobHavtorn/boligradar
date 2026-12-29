import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it } from "vitest";

import { App } from "./App";
import { fakeApi, row, search } from "./test/fakeApi";
import type { Job, WorkItem } from "./work";

const show = () =>
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <App />
    </QueryClientProvider>,
  );
const item = (changes: Partial<WorkItem>): WorkItem => ({
  home: null,
  street: null,
  document: null,
  name: null,
  source: null,
  area: null,
  done: 0,
  total: 0,
  ...changes,
});
const job = (kind: Job["kind"], changes: Partial<Job>): Job => ({
  kind,
  items: [],
  waiting: 0,
  reason: null,
  until: null,
  ...changes,
});

it("shows what runs and what waits, and stops one thing", async () => {
  const { work, stopped } = fakeApi([search()], [row(1)]);
  work.push(
    job("collecting", {
      items: [item({ source: "danbolig", area: { kind: "municipality", code: "751" }, done: 3, total: 10 })],
      waiting: 4,
    }),
    job("homes", { waiting: 1, reason: "It goes on after the collection" }),
    job("documents", {
      items: [item({ home: 1, street: "Prøvevej 1", document: 7, name: "Lokalplan 1", done: 12, total: 40 })],
    }),
  );
  show();
  await userEvent.click(await screen.findByRole("button", { name: "Activity: 2 running" }));
  const list = within(screen.getByRole("dialog", { name: "Activity" }));
  const part = (name: RegExp) => within(list.getByRole("region", { name }));
  expect(part(/Collecting/).getByText("danbolig, Aarhus: 3 of 10 pages")).toBeDefined();
  expect(part(/Collecting/).getByText("4 regions wait.")).toBeDefined();
  expect(part(/Collecting/).queryByRole("button", { name: "Stop" })).toBeNull();
  expect(part(/Reading listings/).getByText("1 home waits.")).toBeDefined();
  expect(part(/Reading listings/).getByText("It goes on after the collection.")).toBeDefined();
  await userEvent.click(part(/Reading documents/).getByRole("button", { name: "Stop" }));
  expect(stopped).toContain("/api/documents/7/reading");
  await userEvent.click(part(/Reading documents/).getByRole("button", { name: "Prøvevej 1" }));
  expect(window.location.pathname).toBe("/searches/1/homes/1");
});

it("says when nothing runs", async () => {
  fakeApi([search()]);
  show();
  await userEvent.click(await screen.findByRole("button", { name: "Activity" }));
  expect(await screen.findByText("Nothing runs, and nothing waits.")).toBeDefined();
});
