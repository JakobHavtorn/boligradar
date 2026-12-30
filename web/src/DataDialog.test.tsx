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

async function openTimetables(user: ReturnType<typeof show>) {
  await user.click(await screen.findByRole("button", { name: "Data" }));
  return within(within(screen.getByRole("dialog")).getByRole("region", { name: "Timetables" }));
}

it("shows when the timetables were downloaded, and downloads newer ones", async () => {
  const { timetables } = fakeApi([search()]);
  timetables.installed = {
    downloaded: "2026-12-30",
    first: "2026-12-23",
    last: "2027-03-24",
    weekday: "2027-01-28",
  };
  const user = show();
  const part = await openTimetables(user);
  expect(
    await part.findByText("Downloaded 30 Dec 2026. They cover 23 Dec 2026 to 24 Mar 2027."),
  ).toBeTruthy();
  expect(part.getByText(/departures of 28 Jan 2027, a normal weekday/)).toBeTruthy();
  await user.click(part.getByRole("button", { name: "Download the newest timetables" }));
  expect(await part.findByText("Asks Rejseplanen for the timetables")).toBeTruthy();
  await user.click(part.getByRole("button", { name: "Stop" }));
  expect(await part.findByRole("button", { name: "Download the newest timetables" })).toBeTruthy();
});

it("asks for the roads before the timetables", async () => {
  const { timetables } = fakeApi([search()]);
  timetables.needs_roads = true;
  const user = show();
  const part = await openTimetables(user);
  const button = await part.findByRole("button", { name: "Download the timetables" });
  expect((button as HTMLButtonElement).disabled).toBe(true);
  expect(button.title).toBe("Download the roads first.");
});
